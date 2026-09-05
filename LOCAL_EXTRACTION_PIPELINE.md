# ConceptDNA — Local OCR/ML Extraction Pipeline (Build Spec for Claude Code)

**Task type:** Implementation. Build the system; report in short progress lines, not essays.

**Goal:** Replace the Gemini Vision question-paper extraction pipeline with a fully self-hosted
PaddleOCR + local-ML pipeline that extracts **questions, options, correct answers, AND detailed
solutions/explanations** from a paired PDF upload. After this work, ingestion must run correctly
with **no Gemini credentials present in the environment at all**.

**Repo:** `conceptdna/` — `apps/web` (Next.js + TS + Tailwind), `apps/api` (FastAPI + SQLAlchemy +
PostgreSQL/Supabase, Celery + Redis), `infra/migrations`.

---

## 0. NON-NEGOTIABLE RULES

1. **No external AI API anywhere in the document-extraction path.** Not Gemini, not OpenAI, not a
   hosted OCR service. Everything runs locally. Exam PDFs never leave the server.
2. **Do not delete unrelated AI features.** Generative features (AI Question Studio, AI Analysis)
   are out of scope unless they call the *extraction* path.
3. **Canonical hierarchy stays `standard + subject`.** `milestone` is source/audit metadata only.
4. **`question_number` is the ONLY primary mapping key** joining question ↔ answer ↔ solution.
   Never use an ML model or semantic similarity to guess which answer or solution belongs to which
   question. Mismatches become recorded errors routed to review, never silent assignments.
5. **Lifecycle unchanged:** `draft → extracted → pending_review → approved → published`, plus
   `rejected` and `flagged`.
6. **`is_retired` soft retirement stays.** No hard deletes of questions, ever.
7. **Every schema change gets a new migration** in `infra/migrations`. Never edit an applied one.
8. **Follow existing repo patterns.** Read a working router/service/page before writing a new one.
   No second API client, no second queue system, no second storage provider, no new state manager.
9. **Don't overengineer.** Use pretrained open-source models as-is. The project-specific intelligence
   lives in segmentation, deterministic mapping, classification, validation, confidence scoring, and
   the review workflow — not in training an OCR model from scratch.
10. **Stop and ask me one short question** before changing auth, pricing, the canonical hierarchy,
    dropping a table, or adding a paid service. Otherwise keep going without waiting for approval.

---

## 1. WHAT AN UPLOAD ACTUALLY IS

Every ingestion job is **two paired PDFs**:

| Document | Contains |
|---|---|
| **PDF A — Question Paper** | numbered questions, stems, options, formulas, tables, diagrams |
| **PDF B — Answer Key & Solutions** | *Section 1:* the answer key table (e.g. `1 → (2)`) · *Section 2:* "Hints & Solutions" — full worked explanations with derivations, equations, tables, diagrams |

**PDF B is not just an answer key.** Do not implement it as one. The pipeline must auto-detect the
two sections inside PDF B rather than assuming the whole file is a key table, and it must extract
the detailed solutions as first-class structured content.

The complete target record:

```
{
  question_number, stem, options, correct_answer,
  solution: { explanation_text, solution_steps, formulas, tables, images,
              source_pages, confidence },
  subject, chapter, difficulty,
  extraction_confidence, classification_confidence, extraction_errors,
  source_question_pages, source_solution_pages
}
```

**Answer key and solution are separate sources of truth and must be cross-validated.**
The answer key gives `correct_answer`. The solution gives the explanation — and *also* usually
restates the answer (`1. (2)`). Extract both independently; if they disagree, record
`ANSWER_SOLUTION_CONFLICT` and flag for review. Never let the solution's leading `(2)` substitute
for real answer-key extraction.

---

## 2. STACK (fixed decisions — don't re-litigate)

| Concern | Component |
|---|---|
| Text detection + recognition | PaddleOCR 3.x — PP-OCRv5 |
| Layout / reading order / multi-column | PP-StructureV3 (PP-DocLayout) |
| Table structure | PP-StructureV3 table module (SLANeXt), HTML/cell output |
| Formula → LaTeX | PP-FormulaNet (PP-StructureV3 formula module) |
| PDF inspection & rendering | PyMuPDF (fitz) |
| Classification | scikit-learn — TF-IDF + LinearSVC / LogisticRegression; tree ensemble for difficulty |
| Model artifacts | joblib, versioned, configurable models dir |
| Queue | existing Redis + Celery |

`PPStructure` from PaddleOCR 2.x is removed in 3.x — use the `PPStructureV3` pipeline API.
Everything must run on **CPU** by default; GPU is an optional env-driven optimization.
The same OCR/layout/formula/table/image stack processes **both** PDFs — solutions get identical
treatment to questions, never plain-text flattening.

LaTeX is the **storage format** for formulas, produced by the formula-recognition model. LaTeX does
not perform OCR. Do not confuse the two.

---

## 3. CANONICAL INTERMEDIATE REPRESENTATION (build first; everything depends on it)

Pydantic models in the document-processing package. Every processor reads and writes this shape.

```python
Block:        id, page, bbox, type, reading_order, confidence
              type ∈ {text, title, option, table, formula, image,
                      heading, step, equation, header, footer, page_number}
TextBlock:    + text
FormulaBlock: + latex, crop_ref
TableBlock:   + rows: list[list[str]], html, n_rows, n_cols
ImageBlock:   + asset_ref, image_type

Page:         page_number, width, height, source ∈ {embedded_text, scanned, mixed},
              blocks: list[Block], ocr_confidence, layout_confidence, errors

Document:     job_id, file_ref, role ∈ {question_paper, answer_solutions},
              page_count, pages: list[Page], errors

# --- PDF B section split ---
KeySection:      page_range, entries: list[AnswerKeyEntry]
SolutionSection: page_range, solutions: list[Solution]

AnswerKeyEntry:  question_number, correct_answer, raw_line, page, confidence

Solution:
  question_number: int
  blocks: list[Block]              # ordered: text / step / formula / table / image
  explanation_text: str            # normalized prose, formulas kept as placeholders
  solution_steps: list[str]
  formulas: list[FormulaBlock]
  tables:   list[TableBlock]
  images:   list[ImageBlock]
  stated_answer: str | None        # the "(2)" the solution itself declares
  source_pages: list[int]
  confidence: float
  errors: list[ExtractionError]

ParsedQuestion:
  question_number, stem, stem_blocks, options: list[Option],
  correct_answer: str | None,
  solution: Solution | None,
  formulas, tables, images,
  source_question_pages: list[int],
  source_solution_pages: list[int],
  confidence: ConfidenceBreakdown,
  errors: list[ExtractionError]

ExtractionError: error_type, message, page, question_number, severity
```

`error_type` enum — minimum members:
`MISSING_QUESTION_NUMBER`, `DUPLICATE_QUESTION_NUMBER`, `MISSING_STEM`, `MISSING_OPTIONS`,
`INVALID_OPTION_COUNT`, `DUPLICATE_OPTIONS`, `MISSING_CORRECT_ANSWER`, `ANSWER_MAPPING_FAILED`,
`MISSING_SOLUTION`, `SOLUTION_MAPPING_FAILED`, `DUPLICATE_SOLUTION_NUMBER`,
`ANSWER_SOLUTION_CONFLICT`, `KEY_SECTION_NOT_FOUND`, `SOLUTION_SECTION_NOT_FOUND`,
`FORMULA_RECOGNITION_FAILED`, `TABLE_RECOGNITION_FAILED`, `IMAGE_EXTRACTION_FAILED`,
`LOW_OCR_CONFIDENCE`, `LOW_CLASSIFICATION_CONFIDENCE`, `PAGE_PROCESSING_FAILED`,
`NEAR_DUPLICATE_QUESTION`.

---

## 4. PHASES

Work in order. Each phase: **build → verify → exit**. Append 3 lines per phase to
`docs/EXTRACTION_BUILD_LOG.md`. Commit per phase: `feat(extraction): phase N — <name>`.

---

### PHASE 0 — Environment bring-up

Get the models running before writing pipeline code. This is where these projects usually die.

**Build**
- Add `paddlepaddle` (CPU build), `paddleocr>=3`, `PyMuPDF`, `scikit-learn`, `joblib`, `numpy`,
  `Pillow` to the API dependencies. Pin versions.
- Configure a model cache dir (`PADDLE_MODEL_DIR`) so models download once and are shared by workers.
  No machine-specific hardcoded paths.
- `scripts/smoke_ocr.py`: loads PP-OCRv5 + PP-StructureV3, runs on one rendered page from each of the
  two sample PDFs, prints detected block types, a recognized text line, a LaTeX string, a table.
- Update the Docker/dev setup so the worker image has the required system libs.

**Exit** — smoke script passes on CPU for both sample PDFs. If a model can't be fetched or run here,
stop and tell me exactly which one and the error.

---

### PHASE 1 — Inventory of the current pipeline

Internal and fast. Produce `docs/EXTRACTION_INVENTORY.md`, one table:

| Call site (file:line) | What it does | EXTRACTION / GENERATIVE / OTHER | Replace? |
|---|---|---|---|

Search: `rg -ni "gemini|generativeai|vision|google.*ai" apps/api apps/web`.

Also record: current upload endpoints, the extraction Celery task, the job model, **which Question
model fields already exist for explanation/solution content** (reuse them — do not duplicate), and
the existing storage helper.

**Exit** — every Gemini call site classified; existing solution/explanation columns identified.

---

### PHASE 2 — Engine interface + feature flag

- `DocumentExtractionEngine` ABC: `extract(job) -> ExtractionResult`, where a job carries **both**
  file refs (`question_paper_file_ref`, `answer_solutions_file_ref`).
- `GeminiExtractionEngine` — thin wrapper over the existing implementation, behaviour unchanged.
- `LocalExtractionEngine` — new, initially `NotImplementedError`.
- Factory on `DOCUMENT_EXTRACTION_ENGINE` (`gemini` | `local`), default `gemini` for now.
- The Celery task calls the factory, never a concrete engine.

**Exit** — existing extraction still works through the wrapper. Nothing regressed.

---

### PHASE 3 — PDF ingestion layer

`pdf_processor`, used identically for both documents:
- Validate (readable, not encrypted, sane page count); clear error otherwise.
- Per page classify `embedded_text` / `scanned` / `mixed` from text density vs. image coverage.
- Render pages at configurable DPI (`PDF_RENDER_DPI`, default 200–300).
- Extract embedded raster images with bboxes.
- Preserve page number, dimensions, source file ref, and `role` (question_paper / answer_solutions).
- Temp workspace cleaned up only after the job commits.

**Verify** — unit tests over a text PDF, a scanned PDF, a mixed PDF assert correct classification.

---

### PHASE 4 — OCR + layout → Blocks

- `ocr_processor`: PP-OCRv5 → text blocks with text, confidence, bbox. For `embedded_text` pages
  prefer the embedded text layer with OCR as fallback; record which path was used.
- `layout_processor`: PP-StructureV3 → region types and **reading order** (this is what handles
  two-column papers). Merge OCR text into layout regions by bbox overlap.
- `text_normalizer`: whitespace, line-break joining, Unicode, OCR artifacts, option-label cleanup.
  **Never aggressively rewrite text inside formula regions.**
- Model loading: per-worker-process singleton, lazily initialized on `worker_process_init`.
  Never load models per page or per task.

**Exit** — `Page.blocks` populated and correctly ordered for both PDFs, including multi-column pages.

---

### PHASE 5 — Tables, formulas, diagrams

- `table_processor`: table regions → structured rows/cells + HTML. Never flatten to text.
- `formula_processor`: crop → PP-FormulaNet → LaTeX + confidence + bbox + crop ref. Must handle
  fractions, roots, powers, sub/superscripts, integrals, summations, matrices, Greek letters,
  vectors, limits, trig, chemistry notation. On failure record `FORMULA_RECOGNITION_FAILED`, keep the
  crop, continue.
- `image_processor`: diagram/figure regions → crop or extract original → store via the **existing**
  storage helper → `asset_ref`. If a diagram contains text, OCR the crop and attach as supplementary
  text. **Never fabricate a textual description of a diagram.**

Applies to both PDFs — solution derivations are formula-dense and are the main consumer of this phase.

---

### PHASE 6 — Question segmentation + options (PDF A)

`question_segmenter` — deterministic, layout-aware, no ML:
- Detect starts: `1.` `2.` / `Q1` `Q.1` `Q 1` / `Question 1`, validated against **monotonic
  numbering**, not pattern alone (this is what stops numeric text inside options from creating
  phantom questions).
- Assign every block between two starts to the earlier question — formulas, tables, images,
  continuation lines. Support questions spanning multiple blocks and **across pages**.
- `option_extractor`: `A.` `B.` / `(A)` `(B)` / `1)` `2)` / `a)` `b)`. Structured
  `{label, text, order}`, formulas/images inside options preserved as blocks. Options must never
  bleed across question boundaries — assert against the next start's reading order/bbox.

**Exit** — the sample paper yields exactly 180 questions with contiguous numbers; log any gap.

---

### PHASE 7 — PDF B: section detection + answer key + solutions

This is the phase the original plan under-specified. Three separate concerns.

**7a — `document_section_detector`**
Split PDF B into `KeySection` and `SolutionSection` by detecting headings
(`ANSWER KEY`, `HINTS & SOLUTIONS`, `SOLUTIONS`) plus structural signals (a dense
number→answer grid vs. prose-and-formula pages). Do not assume the key is exactly page 1.
If either section can't be found, record `KEY_SECTION_NOT_FOUND` / `SOLUTION_SECTION_NOT_FOUND`
and continue with whatever was found.

**7b — `answer_key_extractor`** (over KeySection only)
Parse `1-B`, `1. B`, `1 → (2)`, `Q1 B`, `1) B`, table-formatted keys, and multi-column key grids
(these are usually laid out as a wide table — use the table processor output where available).
Output `AnswerKeyEntry` list. Normalize answers to a consistent form and record the raw line.

**7c — `solution_segmenter`** (over SolutionSection only)
Detect solution starts: `1. (2)`, `2. (1)`, `Sol. 1`, `Solution 1`, `1.` followed by an answer
marker — again validated by monotonic numbering. Everything until the next solution number belongs
to the current solution, including:

```
Solution 1 → text → formula → calculation → diagram → continued text → Solution 2
```

A solution spans multiple lines, multiple blocks, and **multiple pages**. Never assume one solution
equals one block.

Per solution, produce: ordered `blocks`, `explanation_text` (normalized prose with formula
placeholders), `solution_steps` (split on numbered/bulleted steps or derivation lines), `formulas`,
`tables`, `images`, `stated_answer` (the leading `(2)`), `source_pages`, `confidence`.
Duplicate solution numbers → `DUPLICATE_SOLUTION_NUMBER`.

**Exit** — the sample PDF B yields an answer-key list and a solution list, both keyed by number,
with formulas as LaTeX and diagrams as asset refs.

---

### PHASE 8 — Deterministic mapping + cross-validation

`answer_key_mapper` / `solution_mapper` — exact integer join on `question_number` only.

| Condition | Result |
|---|---|
| Question has no key entry | `MISSING_CORRECT_ANSWER`, `correct_answer = null`, → review |
| Key entry has no question | `ANSWER_MAPPING_FAILED` |
| Question has no solution | `MISSING_SOLUTION` → review |
| Solution has no question | `SOLUTION_MAPPING_FAILED` |
| Duplicate number either side | `DUPLICATE_*` error |
| Key answer ≠ solution's `stated_answer` | `ANSWER_SOLUTION_CONFLICT` → **flagged**, both values kept, nothing auto-corrected |
| Answer label not among the question's option labels | `MISSING_CORRECT_ANSWER` → review |

No fuzzy matching, no similarity fallback, no offset correction.

**Exit** — corrupting one key line produces exactly one error and 179 clean mappings, not a
shifted-by-one cascade. Same test for one deleted solution.

---

### PHASE 9 — Local ML classification

`classifiers/` with a shared base (load, predict, `model_version`, threshold config):
- `subject_classifier` — TF-IDF (word) + LinearSVC/LogisticRegression, calibrated for probabilities.
  Labels only from existing approved/published questions. Never invent labels.
- `chapter_classifier` — per-subject model. Features: TF-IDF word + char n-grams, formula tokens
  from LaTeX, subject. **Solution text is a strong signal — include it as a feature when present.**
- `difficulty_classifier` — Random Forest / Gradient Boosting on stem length, option count, formula
  count, math-symbol density, numeric density, table present, diagram present, **solution length and
  solution step count**, chapter, and historical difficulty labels.

**Training CLI** `python -m app.ml.train --target subject|chapter|difficulty`: exports labeled
questions, trains, reports accuracy/F1 on a held-out split, writes a versioned artifact. Below
`ML_MIN_TRAINING_SAMPLES`, **do not train** — report insufficient data; the classifier returns
`unclassified` with confidence `0.0`.

**Hard rule:** heuristics are never reported as ML predictions. Below-threshold predictions keep
their low confidence and get flagged — never upgraded.

---

### PHASE 10 — Confidence + validation

`confidence.py` — one documented deterministic function. Components in `[0,1]`:
`text_confidence`, `formula_confidence`, `layout_confidence`, `option_confidence`,
`mapping_confidence`, `solution_confidence`, `classification_confidence`. Combine with documented
weights and **hard caps rather than averaging failures away** — a failed answer mapping or an
`ANSWER_SOLUTION_CONFLICT` caps overall confidence regardless of perfect OCR. Weights and caps are
named constants with comments.

`validator.py` runs all checks, including, per question where both sources exist:

1. question number present 2. correct answer present 3. solution present
4. key answer agrees with the solution's stated answer 5. solution attached to the right question
6. formula blocks valid 7. images attached to the right question 8. source page refs preserved

Plus the question-side checks (missing stem/options, invalid option count, duplicate options,
low OCR confidence, near-duplicate). Errors are persisted; **nothing is auto-repaired**.
Below-threshold items land in review as `flagged`, never auto-approved.

---

### PHASE 11 — Orchestration + persistence

- `pipeline.py` composes the processors as small ordered steps — **not** one giant Celery function.
  The task orchestrates and updates status only.
- Both PDFs processed in one job. Page-level parallelism bounded by `EXTRACTION_MAX_WORKERS`
  (default 1–2). Never spawn a model process per page.
- Job states: `queued`, `processing`, `completed`, `partial`, `failed`, `cancelled`, with progress
  (`pages_done / total_pages`, current stage, which document). Reuse the existing job model; migrate
  only for genuinely missing fields.
- Per-page error isolation: one bad page → `PAGE_PROCESSING_FAILED`, job continues, ends `partial`.
  Never swallow exceptions; log technical detail server-side, no secrets.
- **Database:** inspect first. Reuse existing explanation/solution columns if they exist. If not, add
  the minimum: solution text/blocks (JSONB), solution formulas/tables/image refs, `stated_answer`,
  `source_question_pages`, `source_solution_pages`, solution confidence, and the error list — plus
  per-question confidence components and model versions. One migration, no duplicated columns.
- Persist in one transaction at `pending_review` (or `flagged`).
- Retry re-enqueues a failed job, resuming from persisted page results where possible; surfaces in
  the existing **Failed Jobs** module.
- Delete temp artifacts only after commit. Never delete source PDFs.

**Exit** — upload pair → job id → worker → complete question records (stem, options, answer,
solution) in `pending_review`, with `DOCUMENT_EXTRACTION_ENGINE=local`.

---

### PHASE 12 — Frontend

Update existing pages only; no new design system.

- **Uploads / Question Paper + Answer Key:** paired upload (paper + key&solutions), standard,
  subject, source metadata, milestone; live job status (Queued/Processing/Completed/Partial/Failed)
  with progress and per-page errors.
- **Review Queue — the full record, in this shape:**

```
Question 1
[stem, with rendered formulas]
A. …  B. …  C. …  D. …
Correct Answer: B

Solution / Explanation
[explanation text, rendered equations, tables, diagrams]

Source: Question PDF p.2 · Solution PDF p.14
Confidence: Extraction 94% · Classification 91%
Errors: none
[Edit] [Approve] [Reject] [Flag]
```

  The solution is **editable exactly like the stem and options**. Conflicts
  (`ANSWER_SOLUTION_CONFLICT`) show both values side by side so the admin can pick.
- **Question Bank:** same rich rendering; `is_retired` filtering unchanged.
- **Student side:** question → options → result → solution/explanation, following the existing
  student flow. **Students never see raw LaTeX** where rendering is available.
- **LaTeX rendering:** reuse an existing equation renderer if one exists; otherwise add KaTeX and use
  it in Review Queue, Question Bank, question detail, test preview, student test, and results.

---

### PHASE 13 — Tests

Backend coverage: text PDF · scanned PDF · math-heavy PDF · physics paper with diagrams ·
table-heavy paper · multi-column paper · multi-line questions · **PDF B section detection** ·
answer-key extraction · **solution segmentation across pages** · answer mapping · solution mapping ·
answer/solution conflict · missing question number · duplicate question number · missing solution ·
low-confidence routing · formula extraction · diagram association · table extraction ·
subject/chapter/difficulty classification · failed-page handling · retry · full end-to-end upload.

**Integration test against the real sample pair:**
`MS-05_05-Jul-2026_Weekday_Dropper_Ph-1_Code_192_Questions.pdf` +
`MS-05_05-Jul-2026_Weekday_Dropper_Ph-1_Code_192_Answer Key & Solutions.pdf`

Assertions are **structural, never hardcoded values**: 180 questions extracted · question numbers
contiguous 1–180 · every question has ≥1 option set of the expected size · ≥95% have a mapped
`correct_answer` · ≥95% have a mapped solution with non-empty content · zero silent mappings (every
gap has a recorded error) · formulas present as LaTeX · diagram assets retrievable · source page
refs populated for both PDFs. Do not assert that Q1's answer is 2 — assert it was *extracted from
the key*, not invented.

Keep model inference out of unit tests by faking the processor layer at the IR boundary — that's what
the IR is for. Real model calls live in a small marked integration suite.

**Exit** — backend suite green; frontend typecheck/build green.

---

### PHASE 14 — Benchmark

`python -m app.ml.benchmark <question_pdf> <solutions_pdf>` reporting: page counts, total time, avg
page time, pages/sec, and stage breakdown (OCR, layout, table, formula, question segmentation,
solution segmentation, mapping, classification, DB persist), plus peak RSS and GPU usage where
available. Run over 10 / 25 / 50 / 100-page inputs.

**Do not state any throughput number you have not measured.** Put the measured table in the log.

---

### PHASE 15 — Parity, cutover, Gemini removal

1. Run both engines over the same sample pair. Compare question count, question numbers, option
   counts, mapped answers, **solution coverage and solution length**, formula count, table count,
   diagram count, classifications, confidence. Write the diff table to the log.
2. Fix the gaps the diff exposes.
3. Flip the default to `DOCUMENT_EXTRACTION_ENGINE=local`.
4. Remove the Gemini extraction engine, prompts, client usage, and config **from the extraction path
   only**. Leave generative features untouched.
5. `rg -ni "gemini|generativeai"` over the extraction package returns nothing.

---

### PHASE 16 — Final verification

Run with **`GEMINI_API_KEY` unset/removed**:

- [ ] Paired upload → job → Celery → complete questions in `pending_review`.
- [ ] Stem, options, correct answer, **and detailed solution** all extracted and associated by `question_number`.
- [ ] PDF B's key section and solutions section detected separately; neither substitutes for the other.
- [ ] Answer key cross-validated against the solution's stated answer; conflicts flagged, not corrected.
- [ ] Formulas stored as LaTeX and rendered in UI (question *and* solution); tables structured; diagrams retrievable.
- [ ] Missing/duplicate numbers produce recorded errors and review routing — never a silent or shifted assignment.
- [ ] Subject/chapter/difficulty predicted locally, or honestly `unclassified`.
- [ ] Confidence components and errors persisted; low-confidence flagged, never auto-approved.
- [ ] A failed page yields a `partial` job visible in Failed Jobs, retryable.
- [ ] Source page references preserved for both PDFs.
- [ ] Lifecycle intact; `is_retired` respected; no student-facing regression; students see rendered solutions, not LaTeX.
- [ ] Migrations clean; backend tests and frontend build pass.
- [ ] Benchmark reports measured numbers.
- [ ] No Gemini reference in the extraction path.

---

## 5. CONFIGURATION (env only, no hardcoded paths)

```
DOCUMENT_EXTRACTION_ENGINE=local        # local | gemini
OCR_DEVICE=cpu                          # cpu | gpu
FORMULA_DEVICE=cpu
LAYOUT_DEVICE=cpu
PADDLE_MODEL_DIR=/var/lib/conceptdna/models
PDF_RENDER_DPI=250
EXTRACTION_MAX_WORKERS=1
EXTRACTION_PAGE_TIMEOUT_SECONDS=120
OCR_MIN_CONFIDENCE=0.60
FORMULA_MIN_CONFIDENCE=0.55
SOLUTION_MIN_CONFIDENCE=0.55
CLASSIFICATION_MIN_CONFIDENCE=0.65
EXTRACTION_REVIEW_THRESHOLD=0.75
ML_MODEL_DIR=/var/lib/conceptdna/ml
ML_MIN_TRAINING_SAMPLES=200
```

---

## 6. IF YOU RUN OUT OF CONTEXT

Commit what compiles, update `docs/EXTRACTION_BUILD_LOG.md` with the exact next step, and tell me:
`Resume at Phase N, step <one line>.`

---

## 7. FINAL REPORT (short)

1. What was implemented. 2. Gemini extraction call sites removed/replaced. 3. New pipeline modules.
4. Files changed. 5. Test results. 6. Benchmark table. 7. Remaining limitations.

No theory. Build the system.

---

## 8. START

Begin at **Phase 0**. Continue phase to phase without waiting for approval, except where §0 rule 10
says to ask. Keep messages short; put the work in the code.
