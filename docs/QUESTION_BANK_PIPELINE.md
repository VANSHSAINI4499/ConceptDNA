# ConceptDNA — New Question-Bank Pipeline Reference (`pdf_ingest`)

**Audience**: a new developer joining the project. This document explains exactly how the codebase behaves today — nothing here is aspirational or planned, it is what the code in this repository actually does as of 2026-09-03.

**Scope**: `apps/api/app/ai_pipeline/pdf_ingest/`, the `POST/GET /admin/question-papers` endpoint (`app/admin/router.py`), `app/questions/source_document_models.py`, migrations `0028`/`0029`.

**Relationship to the old pipeline** (`docs/AI_PIPELINE.md`): this is a **second, parallel, coexisting** ingestion path, not a replacement. The old vision-first pipeline (`Upload`/`ExtractionJob`, `POST /admin/uploads`) is untouched and still the only ingestion mechanism for a paper that has no separate answer-key document. This pipeline exists for the far more common real case: a question paper **paired with its own answer-key-and-solutions PDF**, which lets extraction be almost entirely deterministic instead of AI-driven.

---

## 0. The one rule that governs everything else

**Milestone/phase is source-document metadata. It is never a classification.** The only classification that matters to the product is `standard ∈ {11th, 12th, dropper}` × `subject ∈ {Physics, Chemistry, Botany, Zoology}`. Questions from different source milestones/phases merge into one bank per standard+subject. No code path in test generation, recovery, or adaptive practice may ever branch on which paper or upload a question came from — verified true today (Phase 9's audit).

This codebase already has an unrelated, real, currently-used feature literally named "milestone" (`Test.test_type == "milestone"`, full-length gamified tests) and a planned feature named "batch" (admin student-cohort grouping). Neither word is reused anywhere in this pipeline's schema — the source-folder-provenance field is named `source_folder_label` specifically to avoid that collision.

---

## 1. Manual upload flow

**Endpoint**: `POST /admin/question-papers`, multipart (`question_pdf`, `solution_pdf`, `standard`), `require_role("admin")` — same Supabase-JWT bearer auth as every other admin endpoint, nothing new. Job-based, like every other ingestion mechanism in this codebase (`ExtractionJob`, `ClassificationJob`, `AnswerKeyJob`, `ValidationJob`, `UnifiedAIJob`, `VerificationJob`) — never synchronous.

**What happens, in order:**

1. **Synchronous validation** (all of this runs in the request, before any row is created):
   - `standard` must be one of `("11th", "12th", "dropper")`.
   - Both files: non-empty, real PDF magic bytes (`%PDF-`, not filename/content-type), under `max_upload_mb`.
   - **File-hash duplicate check** (`persistence.check_duplicate_source_documents`) — computes SHA-256 of both files, checks against every `source_documents.file_hash` already in the bank. A match → **`409 duplicate_source_document`**, naming which file, the existing file's name, its `SourceDocument` id, and (if resolvable) which `TestPaper` it already belongs to. Nothing is created.
   - **Pairing** (`pairing.pair_documents`) — content-sniffs each file's first page (looks for the literal string "answer key", case-insensitive) to confirm one is a question paper and the other is answer-key-and-solutions, cross-checked against filename convention. A mismatch or ambiguity → **`400 pairing_review_required`** with the specific reasons. Works regardless of which multipart field each file was put in — pairing resolves that, not the caller.
2. Only once both checks pass: a `TestPaper` row is created immediately (`ingestion_status="uploaded"`, `test_name` set to a placeholder derived from the filename — real parsed metadata overwrites it once extraction actually runs), a `QuestionPaperIngestionJob` row (`status="queued"`), both PDFs uploaded to staging storage keys keyed by the job's id, and `workers.tasks.run_question_paper_ingestion.delay(...)` is dispatched.
3. Response: `201` with the job (`id`, `status`, `test_paper_id`, `report: null`).
4. **Poll** `GET /admin/question-papers/{id}` until `status` is `succeeded` or `failed`. `report` is the full structured JSON below once finished.

**Known limitation, stated explicitly**: `TestPaper.ingestion_status` cannot observe real progress between "extracting"/"mapping"/"validating" — `run_ingestion()` runs all four pipeline stages as one atomic call with no intermediate callback. The status goes straight from `"processing"` to a final state. Splitting that into real per-stage progress reporting is separate, unbuilt work.

**Known limitation**: no re-ingestion path exists. A `409` is a hard dead-end today — if a paper genuinely needs correction/reprocessing, there is no `POST .../reingest`. The only way around it currently is a direct DB delete of the existing `SourceDocument` row, which is not exposed anywhere and not recommended ad hoc.

---

## 2. Supported standards and subjects

`standard ∈ {"11th", "12th", "dropper"}` — validated at upload, stored on `Question.standard` and `Profile.standard` (both nullable at the DB level; see §7). `subject ∈ {"Physics", "Chemistry", "Botany", "Zoology"}` — free string on `Question.subject`, not a DB enum, matching the pre-existing column.

**Standard normalization** (`standard_normalizer.normalize_standard`) accepts real-world variants: `11`, `XI`, `Class 11`, `11th Standard` → `11th` (same pattern for 12th; `Dropper`/`Repeater`/`Dropper Batch` → `dropper`). Unresolved input returns `None` — never a guess. Regex note: uses letter-based lookaround (`(?<![A-Za-z])...`), not `\b` word boundaries — Python's `\b` treats `_` as a word character, so it would silently fail to match keywords in underscore-delimited filenames like `AITS-05_DROPPER_Set-01...` (a real bug found and fixed during the Phase 9 backfill).

---

## 3. Source document structure

Two new tables (migration `0028`), separate from the old pipeline's `Upload`/`ExtractionJob`:

**`source_documents`** — one row per uploaded PDF (`document_type ∈ {question_paper, answer_key_solutions}`). Carries `file_hash` (unique-indexed — the DB-level backstop behind the 409 check), `category_at_ingestion` (the standard chosen at upload), `source_folder_label` (optional, audit-only provenance — never read by any classification or test-generation code), `source_type` (`manual_upload` today; `google_drive` reserved, see §8).

**`test_papers`** — one row per paired upload. Metadata only (`test_name`, `phase`, `test_code`, `standard`, links to its two `source_documents`, `ingestion_status`, `total_questions`) — **never a question-bank partition**. No test-generation query may reference this table.

**`question_paper_ingestion_jobs`** (migration `0029`) — the job tracker, structurally identical to every other job table in this app (`celery_task_id`, `status`, `report` JSONB, `error_message`, timestamps). `TestPaper.ingestion_status` is a coarse mirror updated in lockstep, same relationship as `Upload.status`/`ExtractionJob.status` in the old pipeline.

---

## 4. Question extraction and mapping logic

Entirely deterministic — **no AI/LLM call exists anywhere in this pipeline today** (see §9 for the one place that was designed to need one and doesn't yet).

- **Text extraction** (`question_parser.py`, `answer_key_parser.py`, `solution_parser.py`): native PDF text layer (PyMuPDF), not vision. Verified live against the real fixture: plain-prose questions extract perfectly; any question with an embedded equation-editor object (fractions, exponents) extracts with Private-Use-Area glyphs and fragmented line layout — detected by `text_quality.py` and flagged, never silently trusted.
- **Question anchoring**: `question_number` is the deterministic key throughout — never page number or stream position. A real bug found and fixed: a cover page's own numbered instructions list (also 1–9) could win the anchor for a real question via naive lookahead; fixed by bounding each candidate's scoring window to the next raw candidate rather than a fixed character count, plus rejecting numeric-only same-line continuations (a bare `17.81` isolated on its own line by garbled math looks identical to a real `17. <stem>` anchor otherwise).
- **Subject assignment** (`subject_assignment.py`): primary signal is the answer-key PDF's own printed subject headers (`(PHYSICS)`, `(CHEMISTRY)`, etc.) — real header detection, not a hardcoded rule. The question paper itself carries no subject-name headers, only topic names, which would force a brittle topic→subject lookup table if used instead. A fixed-range fallback exists but must be passed explicitly per-paper by the caller; there is no global default, so a differently-shaped paper never silently inherits another paper's ranges.
- **Standard assignment**: admin's selection at upload is authoritative; cross-checked against the paper's own printed text (e.g. "11th NEET") — a mismatch is reported (`MappingResult.standard_mismatch`), never silently auto-corrected in either direction.
- **Mapping** (`mapping.py`): deterministic join of the three independently-parsed pieces on `question_number`. Every join-level inconsistency (missing answer, missing solution, answer-key vs. solution disagreement, unassignable subject/standard) sets `needs_review=True` with a human-readable reason — a flagged record is still returned, never dropped.

---

## 5. Validation rules

All ten checks from the architecture plan are implemented in `validation.py`, each numbered and traceable:

| # | Check |
|---|---|
| 1 | Question number present, unambiguous |
| 2 | Four options present |
| 3 | Answer maps to the question, in range, and agrees with the solution's own restated option |
| 4 | Solution maps to the question, no orphan |
| 5 | Standard and subject both assigned |
| 6 | No unexplained question-number gaps (paper-level) |
| 7 | No duplicate content (fingerprint-based, see §6) |
| 8 | Source page reference preserved |
| 9 | Extraction confidence acceptable (stem **and** solution text quality — a real bug found live: this originally only checked the stem, silently passing a question whose *solution* was corrupted) |
| 10 | The two source documents actually pair as the same test (paper-level) |

A failure never drops a record — it sets `validation_status="needs_review"`; the record is still persisted, just flagged, matching the same "never auto-publish" posture as the old pipeline (`Question.status` starts and stays `"pending_review"` regardless of confidence).

**Real, measured result on the reference fixture** (`tests/fixtures/sample_papers/ms01_11th_phase2/`, 180 questions): 70 flagged for stem/solution text-quality issues (39%), plus content duplicates found against the live bank when checked (`existing_fingerprints` wired from a real query — 2 found on one live run). This is not a validation bug; it's an honest measurement of how much of this specific paper's math notation survives native-text extraction. See §9.

---

## 6. Duplicate & idempotency strategy

Two independent layers, deliberately different in scope:

- **File-level** (`source_documents.file_hash`, unique-indexed + application check): re-uploading the byte-identical PDF pair is rejected outright (`409`), before anything is created. See §1.
- **Content-level** (`fingerprint.py`): SHA-256 of normalized (`question_text + options`, printed order, not sorted) — `standard`/`subject` are explicitly **not** part of the signal (two questions can legitimately share both). Checked both within the current batch and against the live bank (`persistence.load_existing_fingerprints`, queried once per run, ~1,800+ rows at current bank size). A match sets check 7's flag; never silently deduplicated away.

---

## 7. Database structure — everything new, exactly

Migration `0028` (additive, no existing column/row touched):
- `questions`: `standard` (nullable — 1,811 pre-existing questions had none; backfilled deterministically from each one's source upload filename, see §9), `question_number`, `fingerprint`, `source_document_id` (FK, `ON DELETE SET NULL` — deliberately not `CASCADE` like the old pipeline's `upload_id`, so deleting an audit row can never take a real question with it), `answer_mapping_confidence`.
- `profiles`: `standard` (nullable, same reasoning — collected at onboarding going forward, admin-backfillable for existing accounts).
- New enum `academic_standard` (`11th`/`12th`/`dropper`), shared across all four columns above — the one enum in this codebase's job-table-heavy schema that's intentionally reused rather than duplicated per column, since all four are the literal same concept.
- New tables `source_documents`, `test_papers` (both RLS-enabled, zero policies — same PostgREST default-deny posture as every other table).

Migration `0029` (additive): `question_paper_ingestion_jobs`.

**Test-generation impact** (Phase 9, verified with a dedicated test asserting the real filter criteria, not just behavior): `Question.standard == student.standard` is now a required filter in `_candidates`/`_select_questions`/`_allocate_with_fallback` (`app/tests/service.py`), the adaptive practice engine's topic listing and fallback draw (`app/analytics/adaptive_practice.py`), and the Recovery Engine's inventory query (`app/recovery_engine/service.py`). A student with no `standard` set gets a loud, explicit `StudentStandardNotSetError` (→ `400 standard_not_set`) at every one of these entry points — never a silently empty candidate pool.

---

## 8. Future Google Drive ingestion

`source_documents.source_type` already has a `google_drive` enum value, unused by any real code path today — added specifically so this column never needs a migration when that source is built. The plan's intent (per the architecture document this pipeline was built from) is that only the **input stage** changes — a Drive file gets downloaded to bytes and handed to the exact same `pairing → extract → map → validate → persist` pipeline `run_ingestion()` already runs unchanged today. No design work beyond that placeholder has been done.

---

## 9. Known limitations (honest, not aspirational)

- **No vision fallback exists.** `needs_review` questions (text-quality-flagged) stop there — nothing automatically re-tries them through the old pipeline's vision extractor (`app.ai_pipeline.extractor.extract_page`), even though that function is fully capable of it and was explicitly *demoted, not deleted*, for exactly this purpose. Wiring it is real, separate, cost-bearing work (real Gemini spend per flagged question) — deliberately not done as part of this endpoint.
- **No admin UI.** The endpoint is only reachable via direct API call today — no upload form, no job list/detail view. Scoped out explicitly to keep this work reviewable; a natural next phase.
- **Full HTTP-endpoint success path is still unverified end-to-end.** The extraction/mapping/validation logic is proven (Phases 7–8, direct-script invocation against the real fixture). The job/Celery-wiring layer specifically — `POST` → queued → Celery picks it up → `succeeded` with a full report, all through the real HTTP endpoint — has only been exercised as far as the synchronous `409` duplicate-reject path (confirmed live, working correctly). The success path through the live endpoint is pending the next genuinely new paper upload.
- **No date/test-code parsing.** `TestPaper.test_date`/`test_code` are left `None` — the source text's date format is ambiguous without a confirmed locale convention, and `test_code` exists only in the filename, not wired through yet.
- **`question_type` is not classified.** Every question from this pipeline is stored as `"single_correct"` regardless of whether its content reads as assertion-reason, match-the-following, etc. — a deliberate simplification (the interaction pattern is identical: pick one of four options), not an oversight.
- **Standard/Profile backfill was a one-time script, not a repeatable migration path.** Existing questions were backfilled from `Upload.filename` (`apps/api` scratch script, not checked into `scripts/`); existing student profiles were backfilled by direct, individually-confirmed assignment (5 real accounts, no signal existed to derive them automatically). Neither is an automated, re-runnable process — fine for a one-time cutover, worth building properly if this ever needs to run again at scale.
