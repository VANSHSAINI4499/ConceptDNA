# ConceptDNA AI Ingestion Pipeline — Complete Reference

**Audience**: a new developer joining the project. This document explains exactly how the codebase behaves today, from the moment an Admin uploads a PDF to the moment a question is published — nothing here is aspirational or planned, it is what the code in this repository actually does as of 2026-08-05.

**Scope**: `apps/api/app/ai_pipeline/`, `apps/api/workers/`, `apps/api/app/questions/`, `apps/api/app/admin/`, `apps/api/app/core/`, and the corresponding Admin Review pages in `apps/web/src/app/admin/`.

Two things to internalize before reading further, because they explain almost every design decision below:

1. **Vision-first, always.** Every AI stage that touches question content reads a rendered PNG image, never the PDF's raw text layer. The text layer on real NEET papers is empirically unusable — collapsed word spacing, scrambled math, severed question numbers, destroyed table structure (see `Architecture.md` and `Memory.md` for the forensic detail). The text layer survives in the codebase only as a secondary signal (declared-topics extraction, quality-report expected-count detection).
2. **An honest failure beats a confident wrong answer, everywhere.** Every prompt in `prompts.py` explicitly instructs the model to lower its confidence or flag ambiguity rather than guess. Every scoring function in `confidence.py` treats the model's self-reported confidence as necessary but not sufficient. Nothing in this pipeline ever auto-publishes a question — that gate is structural (`Question.status` starts and stays `pending_review` until an Admin acts), not just a policy.

---

## 1. Two Pipeline Generations Exist Side-By-Side

Before stage-by-stage detail, the most important structural fact: **there are two parallel post-extraction pipelines in this codebase right now**, both fully live:

- **Legacy (three-stage)**: Classification → Answer Key → Validation, each its own Celery task, its own job table, its own AI call per question. Built first, still the default.
- **Unified (one-stage)**: Classification + Answer Key + Self-Validation in a single Gemini call per question (`unified.py` / `unified_service.py` / `UnifiedAIJob`), built afterward to cut cost/latency (three round-trips and three re-sent crop images collapse into one). It writes to the **exact same** `Question` columns and `extra` JSON shape the legacy trio writes, so the Admin Review UI needed zero changes to support it.

Both are wired into `workers/tasks.py` and both are gated **off by default** (`auto_chain_unified: bool = False`, alongside three other `auto_chain_*` flags). Nothing auto-chains unless an env var turns it on; every stage today is normally admin-triggered one at a time via the Admin Review UI's per-upload panels. Treat "which pipeline runs" as an operational choice, not a hardcoded path — check `Settings.auto_chain_*` and which job-creation button an Admin actually clicked.

**A third, entirely separate ingestion path also exists** (`app/ai_pipeline/pdf_ingest/`, `POST /admin/question-papers`) — deterministic text extraction for a question paper paired with its own real answer-key PDF, no AI call involved. See `docs/QUESTION_BANK_PIPELINE.md`. It does not replace anything documented in this file; the vision-first pipeline below remains the only option for a paper with no separate answer key.

---

## 2. Stage-by-Stage

### 2.1 Upload

**Purpose**: get the source PDF into durable storage and kick off extraction, without ever processing it inline in the request (Rules.md: extraction work must be queued).

**Flow**
- **Input**: `POST /admin/uploads`, multipart file, Admin-authenticated (`require_role("admin")`).
- **Processing** (`app/admin/router.py:create_upload`):
  1. `reconcile_stale_jobs(db, ExtractionJob)` runs first — sweeps any previously stuck `running`/`queued` `ExtractionJob` rows before starting a new one (see §8).
  2. Validates the file is non-empty, starts with the real PDF magic bytes (`%PDF-`, not just filename/content-type — a real security check, not a formality), and is under `max_upload_mb` (default 50MB).
  3. Generates a UUID for the upload, builds its storage key (`storage.upload_pdf_key`), uploads the raw PDF bytes to Supabase Storage.
  4. Creates the `Upload` row (`status="uploaded"`) and an `ExtractionJob` row (`status="queued"`), commits both.
  5. Dispatches `extract_upload.delay(upload_id, job_id)` to Celery, records the returned task ID back onto the job row.
- **Output**: `UploadResponse` (id, filename, size, page_count=null yet, status, its jobs list).
- **Database changes**: INSERT `uploads`, INSERT `extraction_jobs`.
- **Storage changes**: one object written, `uploads/{upload_id}/source/{filename}`.

No AI call happens in this stage — it is pure I/O plus a queue dispatch.

### 2.2 Extraction (`extract_upload` Celery task → `extractor.py`)

**Purpose**: turn a PDF into structured, database-persisted questions using vision, not text parsing — this is the single highest-value stage in the whole pipeline, because everything downstream depends on getting the raw content right.

**Flow**
- **Input**: `upload_id`, `job_id` (Celery task args).
- **Processing** (`workers/tasks.py:extract_upload`):
  1. Loads the `Upload`/`ExtractionJob` rows; flips job to `running`, upload to `processing`; commits.
  2. Fetches the raw PDF bytes from storage; renders every page to PNG via PyMuPDF (`renderer.render_all`, `render_dpi=200` — verified legible including superscripts like `m s⁻²`; 150 DPI was not).
  3. Reads the paper's own "Topics Covered" block from page 1's text layer if present (`read_declared_topics`) — a hint, not ground truth, passed into the extraction prompt only (see §12 for why this doesn't currently reach classification too).
  4. Runs `_extract_one_page` for every page **concurrently** (`run_concurrent`, `ai_pipeline_max_workers=5`, `PAGE_MAX_RETRIES=2`): uploads the page PNG to storage, calls `extract_page()` (the actual Gemini vision call — see §3), then structurally validates the result (`_validate_question_structure` — see §9).
  5. As each page's result arrives (**back in the single main thread**, never in a worker thread), `_persist_page_result` assigns per-question crops (`crop_provider.py`, see §7) and persists every question + its options (`_persist_question`) with `status="pending_review"`. Progress (`pages_done`, `questions_extracted`, `failed_pages`, `last_progress_at`) commits after every page.
  6. After all pages finish, a **suspicious-page pass** re-checks any page whose question count falls below 50% of the job's own median (see §9) — replaces that page's rows only if the retry is strictly better.
  7. Builds and stores the quality report (`quality_report.py`, see §9) on the job row.
  8. Sets final `job.status` (`succeeded`/`failed`) and `upload.status` (`extracted` if anything was extracted, else `failed` — these two statuses answer different questions on purpose: "did the job run clean" vs. "is there content to review").
  9. If `auto_chain_classification` or `auto_chain_unified` are on and anything was extracted, queues the next stage.
- **Output**: N `Question` rows in `pending_review`, each with its crop, confidence score, and extraction provenance.
- **Database changes**: UPDATE `extraction_jobs` (repeatedly, progress), UPDATE `uploads` (status, page_count), INSERT `questions` + `options` (one page's worth at a time, single-threaded).
- **Storage changes**: one PNG per page (`uploads/{id}/pages/page-NNNN.png`), one PNG per question crop (`uploads/{id}/crops/pNNNN-qNNNN.png`).

**AI Processing** — see §3 (Model Strategy) and §11 for the exact model chain; see §12 for the prompt (`EXTRACTION_SYSTEM_PROMPT`) and structured output (`_WirePageExtraction` → `PageExtraction`).

### 2.3 Classification (legacy) — `classify_questions` task → `classification_service.py` / `classifier.py`

**Purpose**: assign subject/chapter/topic/difficulty/estimated time to an already-extracted question — deliberately scoped to exactly the fields `Architecture.md`/`PRD.md` document, nothing more (no subtopic, no Bloom's taxonomy — those columns exist on `Question` but are explicitly left `NULL`, per an explicit scope decision recorded in `Memory.md`).

**Flow**
- **Input**: `ClassificationJob` (optionally scoped to `upload_id`, else system-wide).
- **Processing**: `select_unclassified` (`Question.subject IS NULL`, optionally `+ upload_id`) → build detached `_PendingQuestion` snapshots (id, stem_text, options only — **never** the live ORM object, see §5) → `run_concurrent` over them (unbatched: one Gemini call per question; batched: `classify_questions_batch` groups `classification_batch_size` questions per call, off by default) → `_apply_classification` persists onto the loaded `Question` object back in the main thread.
- **Output**: subject/chapter/topic/difficulty/estimated_time_seconds populated; `classification_confidence` set; `confidence_score` recomputed as the min of whatever sub-scores exist so far.
- **Database changes**: UPDATE `questions` (the five fields above, `classification_confidence`, `confidence_score`, `extra['classification']`, `extra['needs_priority_review']`); UPDATE `classification_jobs` (progress, every question).
- **Storage changes**: none — classification is text-only, no image sent.

### 2.4 Answer Key (legacy) — `generate_answer_keys` task → `answer_key_service.py` / `answer_key.py`

**Purpose**: determine the correct option — the source papers carry **no answer key at all** (verified: MS-02 ends at Q180 with no key section), so this stage is the model **actually solving** the question, not checking someone else's work. This is the stage that makes `approve_question`'s "must have a correct option marked" invariant satisfiable without manual entry.

**Flow**
- **Input**: `AnswerKeyJob` (optionally scoped).
- **Processing**: `select_unanswered` (`Question.answer_key_confidence IS NULL`) → snapshot to `_QuestionMeta` → **concurrently fetch each question's crop bytes from storage** (`_fetch_crop`, itself run through `run_concurrent` — this used to be sequential and was a real, fixed dead-time bottleneck, see §12) → concurrently call `generate_answer_key` (vision call, crop + text) → `apply_answer_key_result` persists: marks exactly one `Option.is_correct=True` by **position** in the same sorted-then-enumerated order the model was shown (a real off-by-one bug this project hit and fixed — the real baseline's `order_index` starts at 1, not 0, so a naive index lookup silently resolved to the wrong option).
- **Output**: exactly one `Option.is_correct=True` per question; `answer_key_confidence` set; `extra['answer_key']` (model, confidence, is_ambiguous, explanation, reasoning).
- **Database changes**: UPDATE `options.is_correct` (all siblings, one call), UPDATE `questions` (`answer_key_confidence`, `confidence_score`, `extra`); UPDATE `answer_key_jobs`.
- **Storage changes**: none written; each question's existing crop is **read**.

### 2.5 Validation (legacy) — `validate_questions` task → `validation_service.py` / `validator.py`

**Purpose**: an independent second look — checks the *extraction* (is the stem/options complete and matching the image), the *classification* (is subject/chapter/topic/difficulty actually right), and the *diagram* (does the crop contain the correct figure), all against the image, all in one call since they need the same context.

**Flow**: identical shape to Answer Key — `select_unvalidated` (`validation_confidence IS NULL`) → concurrent crop fetch → concurrent `validate_question` vision call → `apply_validation_result` writes the full `extra['validation']` block (11 boolean/text fields, see schema in §12) and `validation_confidence`.

**Database/Storage changes**: UPDATE `questions` (`validation_confidence`, `confidence_score`, `extra['validation']`), UPDATE `validation_jobs`; storage read-only.

### 2.6 Unified AI Processing — `process_unified` task → `unified_service.py` / `unified.py`

**Purpose**: the same net effect as Classification + Answer Key + Validation, but as **one** Gemini call per question instead of three — cuts three round-trips and three re-sent crop images down to one. Deliberately additive (Phase 1), not a replacement: `auto_chain_unified` is a separate flag from the legacy three, so both remain independently triggerable during the verification window.

**Flow**
- **Input**: `UnifiedAIJob` (optionally scoped). Selection anchor is the same as classification's — `Question.subject IS NULL` — since classification is always produced by this stage too.
- **Processing**: snapshot → concurrent crop fetch → concurrent `generate_unified_result` (one call: classify, answer, self-validate, **in that order within the prompt**, explicitly told not to let an earlier step bias a later one) → `apply_unified_result` writes classification + answer-key fields (bit-for-bit the same `extra` shape as the legacy path, so the Admin UI needed no changes) → `apply_validation_result` persists the self-validation as `extra['validation']`.
- **Confidence-gated second, independent validation pass**: if the question's overall `confidence_score` after the above is still below `unified_second_validation_threshold` (default `0.90`), a **second, real, independent** `validate_question()` call runs (reusing the crop bytes already fetched — no extra I/O beyond the one extra AI call) and its result **overwrites** the self-validation, with `extra['validation']['second_pass'] = True` recorded. Rationale stated directly in the code: a model checking its own just-produced answer in the same call lacks the "fresh eyes" of a genuinely separate pass.
- **Output/Database/Storage**: identical shape to the legacy trio's combined output — this is by design, described in `unified.py`'s own docstring as "why `UnifiedAIResult` composes the three original schemas verbatim rather than inventing a new one."

### 2.7 Admin Review → Approve/Reject/Publish

Covered in full in §10. In one line: nothing above ever changes `Question.status` away from `pending_review` — that transition only happens via `POST /admin/questions/{id}/approve` (or `/reject`, or the bulk-approve endpoint), always an explicit Admin action, always re-checking the "has a correct option" invariant at the moment of approval regardless of what any AI stage already computed.

---

## 3. AI Processing — Models, Prompts, Structured Output, Validation

Every AI stage funnels through **one shared function**: `generate_with_fallback()` in `gemini_router.py`. This is the actual "AI call layer" of the whole pipeline — nothing calls the Gemini SDK directly except this one function.

| Stage | Function | Model list used | Vision input? | Structured output schema |
|---|---|---|---|---|
| Extraction | `extractor.extract_page` | `gemini_extraction_models` | Yes (full page PNG) | `_WirePageExtraction` (wire) → `PageExtraction` |
| Classification | `classifier.classify_question` / `classify_questions_batch` | `gemini_reasoning_models` | No (text only) | `QuestionClassification` / `BatchClassificationResult` |
| Answer Key | `answer_key.generate_answer_key` | `gemini_reasoning_models` | Yes (question crop) | `AnswerKeyResult` |
| Validation | `validator.validate_question` | `gemini_reasoning_models` | Yes (question crop) | `QuestionValidationResult` |
| Unified | `unified.generate_unified_result` | `gemini_reasoning_models` | Yes (question crop) | `UnifiedAIResult` (nests all three above) |

**Why extraction and reasoning use different chains**: extraction is high-volume OCR-like work (one call per page) — its chain (`gemini_extraction_models`) is ordered cheapest/fastest-first, ending with the highest-fidelity `gemini-3.6-flash` as a last resort. Classification/answer-key/validation/unified are judgment tasks where a wrong output silently corrupts a student's data (a wrong topic tag corrupts their weakness profile; a wrong answer key corrupts their score) — that chain (`gemini_reasoning_models`) is ordered **quality-first**, with lite models as the last resort instead of the first choice. Both chains are just ordered Python lists in `config.py`; nothing about the router cares which is which.

**Prompts** live entirely in `prompts.py` — every one is written to demand an *honest* low score/flag over a plausible guess, and every one explains *why* (grading a medical-entrance exam). Full prompt text is in `prompts.py`; the operative instructions per stage:
- `EXTRACTION_SYSTEM_PROMPT`: two-column reading order, known collapsed-spacing defect, LaTeX for math, image vs. text options, "never mark/guess/infer the correct answer" (no answer key exists), lower confidence for anything unclear.
- `CLASSIFICATION_SYSTEM_PROMPT` / `BATCH_CLASSIFICATION_SYSTEM_PROMPT`: exactly the four allowed subjects, NCERT-standard naming, difficulty judged by reasoning steps not text length, batch variant additionally demands each question be classified as if it were the only one in the request (no cross-contamination) and exactly one output per `question_index`.
- `VALIDATION_SYSTEM_PROMPT`: 11 explicit yes/no checks across question/classification/diagram, with the explicit instruction that `figure_attached`/`crop_contains_correct_figure` are vacuously true when the question doesn't reference a figure.
- `ANSWER_KEY_SYSTEM_PROMPT`: reason from the image itself, exactly one of 4 options is correct, `correct_option_order_index` is 0-based, `is_ambiguous=true` whenever more than one option looks defensible.
- `UNIFIED_SYSTEM_PROMPT`: the same three jobs in one call, explicit "do not let SELF_VALIDATION rubber-stamp what CLASSIFY/ANSWER just produced — actively look for reasons those could be wrong."

**Structured output** is enforced via `response_schema` (a pydantic model) + `response_mime_type="application/json"` on every call — Gemini returns `response.parsed`, already a typed object, never raw text to hand-parse. Two real Gemini Developer-API schema restrictions were discovered and are permanently worked around:
1. **No `additionalProperties`** (i.e., no open-ended `dict` field): extraction's `ExtractedQuestion.structured_data: dict` can't cross the wire directly, so `extractor.py` defines a private `_WireQuestion`/`_WirePageExtraction` pair where `structured_data` travels as a JSON-**string** field and gets `json.loads`'d back into a real dict on the way out. The real, provider-neutral `PageExtraction`/`ExtractedQuestion` contract in `schemas.py` is untouched by this — it's purely an extractor.py-internal wire format.
2. **No exclusive bounds** (`gt`/`lt` in a pydantic `Field` becomes `exclusiveMinimum`/`exclusiveMaximum` in JSON Schema, which Gemini rejects): every numeric bound in every schema uses `ge`/`le` instead (e.g. `estimated_time_seconds: int = Field(ge=1, ...)`, not `gt=0`).

**Response validation** happens at two levels, deliberately separate:
- **Schema-level** (automatic): if the model's JSON doesn't match the pydantic schema, `response.parsed` is `None` and the calling function raises `RuntimeError(...)` immediately — this is caught by `run_concurrent`'s retry loop like any other exception.
- **Semantic-level** (explicit, hand-written): `_validate_question_structure()` in `extractor.py` checks that a question's `structured_data` actually has the shape its `question_type` promises (`match_following` needs non-empty `list_i`/`list_ii`; `assertion_reason` needs the words "assertion"/"reason" in the stem; `image_dependent` needs `has_figure=True`) — a structurally valid-looking JSON blob that's internally inconsistent raises `ExtractionQualityError` and gets retried from scratch, exactly like a hard API failure. `classify_questions_batch` separately checks that the returned set of `question_index` values exactly matches what was requested — any mismatch raises and retries the whole batch.

---

## 4. Retry Logic

There are **three distinct, independently-tuned retry mechanisms** layered on top of each other. Understanding which one handles which failure is the single most important thing to get right when debugging a pipeline issue.

### 4.1 Model fallback (inside one `generate_with_fallback` call)
Triggered by exactly two conditions, checked in `_should_fall_back_to_next_model`:
- **429 `RESOURCE_EXHAUSTED`** — Gemini's free-tier daily quota is metered *per model*, so an exhausted model doesn't stop the run, it just advances to the next model in the stage's ordered list (`gemini_extraction_models` or `gemini_reasoning_models`).
- **404 `NOT_FOUND`** — a real, observed case: a newly-created Google Cloud project can lack access to a model an older project's key still uses fine (e.g. "gemini-2.5-flash is no longer available to new users"). Treated identically to quota exhaustion: this (key, model) pair doesn't work right now, try the next model.

**Any other error — network failure, 5xx, any other 4xx — raises immediately.** This is a quota/availability workaround, not a general-purpose retry.

### 4.2 API-key rotation (across `generate_with_fallback` calls)
`GeminiKeyPool` holds an ordered list of keys with a shared, thread-safe "current key" pointer (forward-only for the life of the worker process — an abandoned key is never retried until the process restarts, matching how Gemini's own daily quota recovers). When **every model** in the stage's chain has returned 429/404 for the current key, `pool.advance()` moves to the next key and the **entire model chain is retried from its start** against that key. `advance()` is written to be safe under concurrent exhaustion from multiple worker threads: if two threads both exhaust key #0 at the same instant, only the first actually moves the pointer; the second just retries against the now-current key rather than skipping a key. If no more keys remain, the original `ClientError` is re-raised.

### 4.3 Item-level retry-from-scratch (`run_concurrent`'s `max_retries`)
The outermost layer, one per pipeline stage, all local constants (not yet exposed as settings):
- `PAGE_MAX_RETRIES = 2` (extraction, per page, in `workers/tasks.py`)
- `QUESTION_MAX_RETRIES = 2` (classification/answer-key/validation/unified, per question, in each `*_service.py`)

On **any** exception from the wrapped function — a Gemini error that survived both layers above, a storage I/O error, an `ExtractionQualityError`, a batch index mismatch — `run_concurrent` calls the exact same function again from scratch, up to `max_retries + 1` total attempts, isolated per item: one item exhausting all its retries never stops or delays any other item. A page/question that still fails after all attempts is recorded in `failed_pages`/`failed_questions` (JSONB) with its error and attempt count, and the job as a whole is marked `failed` — **but only after doing everything it could for everything else** (per `Rules.md`: a partial failure must stay visible to Admin, not just silently swallowed).

### 4.4 Resumability
Every stage after extraction is idempotent **by selection query, not by a separate checkpoint table**:
- Classification selects `Question.subject IS NULL`.
- Answer Key selects `Question.answer_key_confidence IS NULL`.
- Validation selects `Question.validation_confidence IS NULL`.
- Unified selects `Question.subject IS NULL` (same anchor as classification, since it always produces classification too).

A question that already has a value in the relevant column is **never re-selected** by a fresh job, whether that job is a genuine retry after a crash or an intentional re-run. This means: (a) a job interrupted mid-run (worker killed) can simply be re-triggered with the same scope and it will only process what's left; (b) running the same job type twice in a row with nothing new to do costs zero API calls (verified live, see `Memory.md`'s classification validation section — a second run against an already-fully-classified scope found `questions_total=0` and made zero Gemini calls).

Extraction itself is resumable at the **page** level via the suspicious-page pass (re-checks and replaces a page's rows in place) and via standalone backfill scripts (`scripts/backfill_missing_pages.py`) that call the same hardened `_extract_one_page` path against specific page numbers.

---

## 5. Parallel Processing

**One shared executor for everything**: `app/core/parallel.py:run_concurrent`. A `ThreadPoolExecutor` (not asyncio — deliberate, since the rest of the pipeline, SQLAlchemy + Celery, is fully synchronous, and every stage here is I/O-bound waiting on an external API, so a thread pool parallelizes that without a bigger asyncio rewrite). Yields `ItemResult`s in **completion order**, not input order — a caller updating a running progress counter gets that for free; a caller needing input order keys off `ItemResult.index`.

**What runs in parallel**:
- Extraction: all pages of one upload, concurrently (`ai_pipeline_max_workers`, default 5).
- Classification/Answer-Key/Validation/Unified: all in-scope questions, concurrently, at the same worker count. Answer-Key/Validation/Unified additionally run their **crop-fetch** step (`storage.get_bytes` per question) through its own `run_concurrent` pass *before* the AI-call pass — this used to be sequential in the main thread (dead time with no AI call happening yet, and a single failed fetch used to crash the whole job); now it's isolated per-question like everything else.
- Classification's batched mode groups N questions into a chunk and sends the whole chunk as **one** Gemini call — the chunks themselves are what get distributed across the thread pool, not the individual questions inside a chunk.

**What stays strictly sequential, and why**:
- **All database writes.** Every stage's worker function (`_extract_one_page`, `_classify_one`, `_generate_one`, `_validate_one`, `_process_one`) touches **zero** ORM objects and does **zero** DB I/O — it returns plain data. Persistence always happens back in the single calling thread, as each `ItemResult` arrives, one at a time. This is not an optimization choice, it's a hard correctness requirement: SQLAlchemy sessions are not thread-safe, and `expire_on_commit=True` (the default) invalidates every loaded object after each commit — a worker thread touching even an *already-loaded* attribute on a live ORM object can race the main thread's next commit and raise `InvalidRequestError: This session is provisioning a new connection; concurrent operations are not permitted`. This was reproduced empirically while building classification (`Memory.md`) and is now a standing rule enforced by convention across every stage: workers get a frozen `dataclass` snapshot (`_PendingQuestion`, `_QuestionMeta`, `RenderedPage`, etc.), never a live `Question`/`Upload`/etc.
- **Extraction's suspicious-page pass** runs after the main concurrent loop finishes, sequentially, because "suspicious relative to this job's own median" is only knowable once every page's count is known.
- **The Celery task chain itself** (extraction → classification → answer-key → validation) is sequential between stages even though each stage is internally parallel — a later stage's selection query depends on the previous stage having actually committed its results.

---

## 6. Database — Per Stage

All four AI-processing job tables (`ExtractionJob`, `ClassificationJob`, `ValidationJob`, `AnswerKeyJob`, and structurally-identical `UnifiedAIJob`) share the same shape: `status`, `upload_id` (nullable — system-wide when null), `questions_total/_done/_retried`, `failed_questions` (JSONB), `error_message`, `created_at/started_at/finished_at/last_progress_at`.

| Stage | Reads | Writes (tables) | Key columns written | Idempotency anchor |
|---|---|---|---|---|
| Upload | `uploads` (none yet) | `uploads`, `extraction_jobs` | `Upload.status`, job `status` | N/A — one-shot |
| Extraction | `uploads`, `extraction_jobs` | `extraction_jobs`, `questions`, `options` | `pages_done`, `questions_extracted`, `failed_pages`, `quality_report`; `Question.*` (all extraction fields), `extraction_confidence` | Page-level: suspicious-page pass re-derives from current DB state; whole-job: a fresh job on the same upload re-extracts everything not yet present (extraction has no "already done" column check — resumability here is at the page/backfill-script level, not job-level like the later stages) |
| Classification | `questions` (+`options` eager-loaded) | `questions`, `classification_jobs` | `subject/chapter/topic/difficulty/estimated_time_seconds`, `classification_confidence`, `confidence_score`, `extra['classification']`, `extra['needs_priority_review']` | `Question.subject IS NULL` |
| Answer Key | `questions`, storage (crops) | `options`, `questions`, `answer_key_jobs` | `Option.is_correct` (all siblings), `answer_key_confidence`, `confidence_score`, `extra['answer_key']` | `Question.answer_key_confidence IS NULL` |
| Validation | `questions`, storage (crops) | `questions`, `validation_jobs` | `validation_confidence`, `confidence_score`, `extra['validation']` | `Question.validation_confidence IS NULL` |
| Unified | `questions`, storage (crops) | `options`, `questions`, `unified_ai_jobs` | union of classification + answer-key + validation columns above | `Question.subject IS NULL` |
| Admin approve/reject | `questions`, `options` | `questions` | `status`, `extra['rejection_reason']` | N/A — explicit action, not idempotent by design |

**Why `confidence_score` is recomputed at every stage**: it's not a single stored opinion, it's `compute_overall_confidence()` = `min()` of whichever of `extraction_confidence`/`classification_confidence`/`validation_confidence`/`answer_key_confidence` exist so far. A stage that hasn't run yet contributes nothing; a stage that *has* run can only ever pull the overall score down, never up. This is the one field the review queue actually sorts on (`ORDER BY confidence_score ASC`, using the `ix_questions_status_confidence` index from migration 0002).

**FK cascade behavior** (load-bearing for anyone writing a cleanup/migration script):
- `questions.upload_id → uploads.id`: **`ON DELETE CASCADE`** (migration 0010 — deliberately changed from the original `SET NULL` once it became clear a deleted upload should take its questions with it).
- `options.question_id → questions.id`: **`ON DELETE CASCADE`** (original, migration 0001).
- `classification_jobs` / `validation_jobs` / `answer_key_jobs` / `unified_ai_jobs.upload_id → uploads.id`: **`ON DELETE SET NULL`** — a job's history is meant to survive its upload being deleted (it becomes a system-wide-looking row instead of vanishing).
- `ai_usage_events.upload_id → uploads.id`: **`ON DELETE SET NULL`**, explicitly documented in the model's own docstring as a financial-record-keeping decision ("you wouldn't delete a receipt because you threw away what you bought").

---

## 7. Storage

Backend: Supabase Storage (interim substitute for the documented long-term choice, Cloudflare R2 — see `Architecture.md`/`Memory.md`), wrapped entirely by `app/core/storage.py`. All key-building lives in three pure functions:

```
upload_pdf_key(upload_id, filename)      -> uploads/{upload_id}/source/{filename}
page_image_key(upload_id, page_number)   -> uploads/{upload_id}/pages/page-{page:04d}.png
question_crop_key(upload_id, page, qnum) -> uploads/{upload_id}/crops/p{page:04d}-q{qnum:04d}.png
```

**PDF storage**: the raw uploaded PDF, written once at upload time, never modified or re-derived. Every downstream stage that needs the PDF (extraction, quality report, crop assignment) re-fetches these same bytes from storage rather than caching them anywhere durable.

**Page rendering**: `renderer.render_all()` (PyMuPDF `get_pixmap`) turns each PDF page into a PNG at `render_dpi=200` — chosen and verified specifically for legibility of exam notation (superscripts, exponents), lazily yielded one page at a time so a worker never holds an entire paper's images in memory at once. Every rendered page is written to storage (`page_image_key`) regardless of whether it ends up being a question's *primary* crop — the full page is always the safety-net fallback (see next).

**Crop generation** (`crop_provider.py`): a **provider chain**, not a single strategy — `CROP_PROVIDERS` is an ordered list a future strategy (e.g. a YOLOv8 detector for scanned/vector-only diagrams) can be appended to with zero changes anywhere else. Today it has exactly one provider, `get_embedded_crop_candidates`, which exploits a real structural fact about these NEET papers: each question block (text + any diagram) is embedded as its own raster image on the page, and `page.get_pixmap(clip=rect)` renders that exact region through the *same* already-correct rendering path used for full pages — sidestepping a real bug where PyMuPDF's `extract_image()` corrupts these images (they use an SMask alpha layer `extract_image()` doesn't composite). Candidates are filtered by size (`MIN_CROP_DIMENSION_PT=20pt`, filters out artifacts like a column-divider line) and by height (`MAX_CROP_HEIGHT_FRACTION_OF_PAGE=0.5`, filters out an oversized embedded image that actually spans multiple unrelated questions — a real defect found on 4/180 questions in production data).

**Crop assignment** (`assign_question_crops`): safety-first, exact-match-only, never fuzzy. It tries two well-defined universes in order: (1) candidate count == total questions on the page ("dense" pages, where nearly every question is its own image block), or (2) candidate count == figure-bearing-question count ("sparse" pages, where only questions with an actual figure/table get an embedded image — matched only into those specific slots). Anything that matches neither count — a stray unfiltered artifact, a genuine partial mismatch — falls back to the **full page** for every question on that page. A wrong silently-assigned diagram is judged strictly worse than a safe, unambiguous full-page crop.

**Crop backfilling**: `scripts/backfill_crops.py` re-runs the (already-built) embedded-image crop pipeline against already-persisted questions that predate this feature or whose page-level match failed at extraction time — replaces only `question_crop_key`'s stored content, never touches `page_image_key`.

**Image lifecycle**: nothing in this pipeline ever deletes or mutates an image once written, except an explicit Admin/operator action (e.g. the benchmark-upload cleanup covered elsewhere in this project's history, or the suspicious-page retry's DB-row replacement, which does *not* delete the old crop object from storage — only its DB row). `Question.source_page_image_url` always points at *some* image (per-question crop or full page) — Rules.md forbids a question ever having no persisted source image, so there is no code path that leaves it null.

---

## 8. Job System

All five job types (`ExtractionJob` plus the four `*_confidence`-anchored ones) share the same operational machinery, described once here.

**Lifecycle / status transitions**: `queued → running → (succeeded | failed | paused | cancelled)`. `queued` is set at job-row creation, before the Celery task even starts. The Celery task entrypoint (`workers/tasks.py`) sets `running` + `started_at` + `celery_task_id` as its very first action. The service function (`run_*_job`) does all the real work, committing progress incrementally, then sets the terminal status itself on normal completion; the Celery task's own `except` block sets `failed` if anything escapes the service function uncaught (belt-and-suspenders — the service functions are also expected to reach their own terminal state, but a truly fatal error, e.g. the job row itself vanishing, is caught one level up).

**Progress tracking**: every job commits `questions_done`/`questions_retried`/`failed_questions` (or extraction's `pages_done`/`questions_extracted`/`failed_pages`) **after every single item**, not just at the end — this is what makes a running job's progress visible via `GET /admin/*-jobs/{id}` while it's still in flight, not just once it finishes.

**Heartbeat**: `last_progress_at` is updated on every one of those same per-item commits — it is not a separate timer or background ping, it rides along on real progress. This is the signal stale-job detection actually checks.

**Stale-job recovery** (`app/core/jobs.py:reconcile_stale_jobs`): the fix for a real, observed failure mode — a hard process kill (crash, SIGKILL, a redeploy) bypasses every `except` block in the job's own code, since there's no code left running to update anything; the row is left saying `running` forever. This function is called automatically at the top of every job-creation endpoint (`create_upload`, `create_classification_job`, etc.) and is also exposed directly as `POST /admin/jobs/reconcile-stale`. It flips two distinct stuck patterns to `paused`:
1. `status="running"` with `last_progress_at` (or, if that's still null, `started_at`) older than `stale_job_threshold_seconds` (default 300s) — a worker that died mid-run.
2. `status="queued"` with `created_at` older than the same threshold — a job that died *before* ever reaching `running` (e.g. a crash while loading its own row), which would otherwise have no timestamp to check against at all.

**Resumability**: covered fully in §4.4 — every stage past extraction is resumable purely by re-running the same job type against the same scope, since selection is a `WHERE column IS NULL` query, not a separate checkpoint. A `paused` job from stale-job recovery is explicitly designed to be safe to just re-trigger fresh (its own `error_message` says so): "already-completed items won't be reprocessed... a fresh run picks up exactly where this one stopped."

**Per-job-type specifics**:
- **ExtractionJob**: the only one with a page-shaped progress model (`pages_total/_done`, not `questions_total/_done`) and the only one with a `quality_report` column (populated once, at the end, not incrementally). Also the only stage with a within-job repair mechanism (the suspicious-page pass) beyond simple per-item retry.
- **ClassificationJob**: the only one with a batched execution mode (`classification_batch_size`), which changes *how* work is chunked but not the job table's shape.
- **AnswerKeyJob**: the only one that *writes* to a different table than `questions` directly (`options.is_correct`) as its primary output.
- **ValidationJob**: purely additive to `questions.extra`/`validation_confidence` — never touches `options`.
- **UnifiedAIJob**: the only one that can trigger a *nested* AI call mid-item (the confidence-gated second validation pass) without that showing up as a separate job row — it's accounted for inside this job's own `questions_done` count.

---

## 9. Quality Assurance

**Extraction quality checks** — two layers, both inside `extractor.py`/`workers/tasks.py`, both feeding the same per-page retry (`PAGE_MAX_RETRIES` via `run_concurrent`):
1. **Zero-questions check**: any page other than the conventional cover page (`COVER_PAGE_NUMBER=1`) that returns zero questions raises `ExtractionQualityError`. This is the fix for the actual root cause of a real 39/180-question gap found auditing the production baseline: a confidently-empty array is a normal, schema-valid return value, so without this check it silently "succeeded" with nothing to show for it.
2. **Structural sanity check** (`_validate_question_structure`): per-type checks only where a real structural drift was actually observed in production data — `match_following` needs non-empty `list_i`/`list_ii`, `assertion_reason` needs the words "assertion"/"reason" in the stem, `image_dependent` needs `has_figure=True`. Deliberately narrow — `structured_data` otherwise stays free-form by design.

**Suspicious page detection**: after the main per-page loop finishes (only possible then, since it needs every page's final count), any page whose count falls below `SUSPICIOUS_PAGE_RATIO=0.5` × the job's own median question-count-per-page gets one automatic re-extraction. The retry's result **only replaces** the original if it's *strictly better* (more questions) — otherwise the original stands and the page is just logged as unresolved. This catches Gemini producing a plausible-but-incomplete page without a hard error being raised.

**Confidence scoring** (`confidence.py`) — the throughline of the whole QA philosophy: a model's self-reported `model_confidence` is **necessary but not sufficient**. Every `score_*` function starts from the model's own number, then applies a series of deterministic, model-independent caps (`score = min(score, cap)`) for specific observed failure patterns, and returns whichever is lower — the model can be confidently wrong, but these checks don't need to trust it to catch that:
- `score_question`: caps for wrong option count (≠4), empty stem, empty option, duplicate option text, unexpected question-number jump, collapsed-word-spacing regex match, "always-review" question types (`match_following`/`image_dependent`/`multi_part_numerical`), any image option, any figure dependency.
- `score_validation`: caps triggered by any specific `False` flag the validator itself returned (incomplete, missing option, missing text, wrong numbering, text mismatch, wrong subject/chapter/topic, unreasonable difficulty/time, figure missing/wrong).
- `score_answer_key`: caps at 0.4 if `is_ambiguous=True`, regardless of the model's stated confidence.
- All three round to 3 decimals and clamp to `[0, 1]`.

**Answer-key confidence**: same mechanism as above (`score_answer_key`), stored in `Question.answer_key_confidence`, folded into the overall `confidence_score` via `compute_overall_confidence`.

**Priority review** (`REVIEW_PRIORITY_THRESHOLD = 0.85`): any question whose overall `confidence_score` drops below this is flagged `extra['needs_priority_review'] = True` — recomputed after *every* stage that touches confidence, so a question extraction was fine with can be newly flagged after classification or validation finds a problem extraction didn't catch. Per `Rules.md`, low confidence **only ever changes review-queue ordering** (default sort is `confidence_score ASC`) — it never drops, hides, or auto-rejects a question.

**Overall review workflow**: Extraction → (optional) Classification/Unified → (optional) Answer Key → (optional) Validation, each independently triggerable and each recomputing the shared `confidence_score`, converging on a queue an Admin works through worst-confidence-first, with every AI-found problem (extraction uncertainty notes, classification uncertainty notes, validation's per-dimension notes, answer-key's ambiguity flag and reasoning) all surfaced together in `QuestionDetailResponse` for that one human decision point.

---

## 10. Admin Review

**Approval workflow** (`POST /admin/questions/{id}/approve`): the single place in the entire codebase that ever sets `Question.status = "approved"` for an individual question. Refuses (`400`, `code: no_correct_option`) unless at least one `Option.is_correct=True` exists — re-checked here regardless of what any upstream AI stage already computed, because trusting every future caller to have remembered the invariant is exactly the kind of thing that silently breaks scoring later.

**Rejection workflow** (`POST /admin/questions/{id}/reject`): sets `status="rejected"`, optionally stores a reason in `extra['rejection_reason']`. No further processing occurs on a rejected question; it simply stops appearing as a live candidate for anything downstream (it's still a real DB row, never deleted).

**Bulk approval** (`POST /admin/questions/bulk-approve`): explicit, Admin-triggered, **never automatic or scheduled** — the endpoint itself is the only thing in the codebase that can flip `status="approved"` for more than one question at once, and only when directly called. Enforces a mandatory dry-run-first UX at the API level: `dry_run` defaults to `True`, so a caller must make one call to preview (`count`, a bounded 20-item `sample_question_ids`, `skipped_no_correct_option`) and then a **second, separate, explicit** call with `dry_run=False` to actually commit. Candidates are `status="pending_review"` questions at or above an Admin-chosen `confidence_threshold`; the "has a correct option" check is re-verified per-candidate even here — anything that doesn't pass is silently excluded from the approved set and counted in `skipped_no_correct_option`, never force-approved.

**Confidence thresholds in play**: `REVIEW_PRIORITY_THRESHOLD=0.85` (review-queue ordering only, not a gate), the Admin-chosen `confidence_threshold` on bulk-approve (a genuine gate, but human-chosen per use, not hardcoded), and `unified_second_validation_threshold=0.90` (triggers a second AI pass, not a human action).

**Why human review is mandatory, structurally**: `Question.status` is defined with exactly three values (`pending_review`, `approved`, `rejected`) and starts at `pending_review` on every single code path that creates a question — there is no fourth value like `auto_approved` and no code path that skips straight to `approved`. This isn't a policy convention layered on top of a system that *could* auto-publish; the schema itself makes auto-publishing require a code change, not a config flip. This directly implements `Rules.md`'s "never auto-publish... no confidence score is high enough to skip this."

---

## 11. Model Strategy

**Extraction chain** (`gemini_extraction_models`, cheapest/fastest first, highest-fidelity last resort):
`gemini-3.5-flash-lite → gemini-3.1-flash-lite → gemini-2.5-flash-lite → gemini-2.0-flash-lite → gemini-2.0-flash-lite-001 → gemini-flash-lite-latest → gemini-2.0-flash → gemini-2.0-flash-001 → gemini-2.5-flash → gemini-flash-latest → gemini-3.6-flash`

Rationale: extraction is high-volume, per-page OCR-like work; a lite model handled the real sample paper correctly (verified live, including the collapsed-word-spacing segmentation and image-option cases) at a fraction of the cost/latency, so cost/speed is optimized first and quality is the fallback, not the default.

**Reasoning chain** (`gemini_reasoning_models`, quality-first, lite models last resort) — shared by classification, answer-key, validation, and unified:
`gemini-3.5-flash → gemini-3-flash-preview → gemini-2.5-pro → gemini-3.6-flash → gemini-2.5-flash → gemini-2.0-flash → gemini-flash-latest → gemini-3.5-flash-lite → gemini-3.1-flash-lite → gemini-2.5-flash-lite → gemini-2.0-flash-lite`

Rationale, stated directly in code comments: per `Architecture.md`, reasoning/classification calls should favor the top-tier model, since a wrong subject/chapter/topic or a wrong answer key corrupts a student's data silently — cheap/fast models are the last resort here, the opposite priority from extraction's chain. (Live-observed caveat: `gemini-2.5-pro` has effectively zero usable free-tier quota, so in practice the chain visibly cascades past it to `gemini-3.6-flash` almost immediately on a fresh key — a real, working-as-designed fallback, not a bug.)

**Fallback order mechanics**: fully covered in §4.1–4.2. In one sentence: walk every model in the chain for the current key (429/404 only advances), and once the whole chain is exhausted for that key, advance to the next key and walk the whole chain again from the start.

**API-key rotation**: `GeminiKeyPool`, a process-wide singleton (`get_default_key_pool`), built once per worker process from `settings.effective_gemini_api_keys()` (prefers the `gemini_api_keys` list; falls back to the single `gemini_api_key` for backward compatibility). Rotation state persists for the life of the worker process — an exhausted key stays skipped for every later question/job in that process too, not just the rest of one call — and only resets on worker restart, deliberately matching how the real daily quota itself recovers.

**Quota handling**: entirely reactive, not predictive — there is no quota-tracking/budgeting logic anywhere; the pipeline simply reacts to a live 429 by advancing, model by model then key by key, and only genuinely fails once every (key, model) combination has been tried.

**Why each model tier is chosen**: extraction favors cost/speed because volume is high and the task (structured OCR from a clear image) doesn't need top-tier reasoning; classification/answer-key/validation/unified favor quality because they're graded, judgment-heavy tasks with real downstream consequences (a wrong topic tag or wrong answer key directly corrupts what a student sees as their own performance data) — a philosophy stated explicitly in both `Architecture.md` and the config file's own comments, not inferred.

---

## 12. Performance

**Concurrency model**: one shared thread-pool executor (`run_concurrent`, §5) used identically by every stage, `ai_pipeline_max_workers=5` by default (one setting, shared across all stages — there is no per-stage override today).

**Batching**: classification only, today (`classify_questions_batch`, gated by `classification_batch_size` — default `1`, i.e. off, unbatched path unchanged). Groups N questions into one Gemini call, tagged under a **distinct usage-tracking stage** (`"classification_batch"`) specifically so its cost/latency can be benchmarked against the unbatched path before it's ever made the default — that benchmark tooling (`scripts/benchmark_classification_batching*.py`) exists but batching is not yet the default anywhere.

**Caching**: none, anywhere in this pipeline. Every AI call is a fresh request; no response caching, no memoization of prompts/results. The only thing that behaves like a cache is `GeminiKeyPool`'s "current key" pointer and `get_settings()`'s `@lru_cache` (config values, not AI responses).

**Prompt optimization implemented**: the Unified stage itself *is* the main prompt-optimization win realized so far — collapsing three separate crop-image-bearing calls (classification text-only + answer-key image + validation image) into one call that sends the crop image exactly once instead of twice, and reasons about all three concerns in one pass instead of three independent round-trips.

**Current bottlenecks, as observed empirically** (documented findings, not speculation):
- Sequential per-page extraction used to serialize an entire paper's Gemini calls one at a time before `run_concurrent` was introduced; now parallelized, but persistence itself is still strictly single-threaded (§5) — a very large paper's DB-write phase is not parallelizable further without relaxing the "one writer" safety guarantee.
- Crop-fetching-then-generating for answer-key/validation/unified used to be fully sequential (fetch crop, then call model, one question at a time) before being split into its own concurrent pre-pass — now two concurrent passes instead of one interleaved sequential loop, which is faster but still two full passes over the item list rather than a single pipeline.
- A full 180-question paper's extraction takes roughly 18-30 minutes wall-clock (documented in `Memory.md`), inherent to N sequential-feeling real API calls even with concurrency=5 — Gemini call latency, not code overhead, dominates.
- Free-tier daily quota (metered per model) is the single most disruptive real constraint observed in production use — the entire model-fallback-then-key-rotation design exists specifically because of it, not as generic robustness engineering.

**Cost optimization techniques implemented**: cheapest-first model ordering for the high-volume extraction chain (§11); the Unified stage's call-count reduction (§2.6); classification batching (built, benchmarked, not yet defaulted on); per-call cost estimation and recording (`gemini_pricing.py` + `AiUsageEvent`, §17) which makes any future optimization measurable rather than guessed. No explicit token-budget capping, prompt truncation, or response-length limiting is implemented anywhere.

---

## 13. Error Handling

**Failure recovery** — layered, outside-in: item-level retry (§4.3) → model/key fallback (§4.1–4.2) → job-level terminal `failed` status with full detail in `failed_pages`/`failed_questions` → stale-job reconciliation (§8) for the case where even the job's own error handling never got to run. Every layer is designed so a failure at one level is caught and isolated before it can cascade to the next.

**Retries**: see §4 in full. The unifying rule stated repeatedly in code comments: retry only a *specific, identified, known-transient* condition (a 429/404 from Gemini, a specific tuple of httpx transport errors in `storage.py`, an `OperationalError` from a dropped DB connection in `db.commit_with_retry`) — never a bare `except: retry` catch-all. A genuinely new/unexpected error type is deliberately allowed to surface immediately rather than being silently absorbed into a retry loop.

**Partial failures**: the pipeline's default assumption is that partial success is the normal case, not an edge case. One page/question failing after retries never stops the others (`run_concurrent`'s per-item isolation); a job with any failures still reports what *did* succeed and is marked `failed` specifically so Admin visibility is guaranteed (`Rules.md`) — `failed` here means "not everything succeeded," not "nothing happened."

**Data consistency**: a page whose extraction succeeded but whose *persistence* failed (a real, observed failure mode — a storage write outlasting its own 3-attempt retry) triggers `db.rollback()` before recording the page as failed, specifically so a later retry (manual or via the suspicious-page pass) never collides with a half-written row. The suspicious-page pass's row-replacement (delete old questions/options for a page, then insert the new set) is wrapped in a single flush-then-insert sequence within the same transaction, not two independent commits, so a crash between delete and insert can't leave a page with zero rows.

**Transaction boundaries**: each `run_*_job` uses one long-lived `SessionLocal()` for the whole job, committing incrementally per item (via `commit_with_retry`, which itself retries a dropped-connection `OperationalError` up to 3 times with backoff — a real, observed failure mode on Supabase's connection pooler during long idle gaps between slow Gemini calls). A commit failure that survives all 3 attempts propagates up and is caught by the Celery task's own `except`, which marks the job `failed` and rolls back. There is no cross-job transaction — each of the five job types is entirely independent at the database level, coordinated only through shared `Question` column state (the `IS NULL` selection anchors), never through a shared transaction.

---

## 14. Complete Sequence Diagram

```mermaid
sequenceDiagram
    actor Admin
    participant Web as Next.js Admin UI
    participant API as FastAPI (/admin router)
    participant Storage as Supabase Storage
    participant DB as Postgres (Supabase)
    participant Queue as Redis/Upstash (Celery broker)
    participant Worker as Celery worker (workers/tasks.py)
    participant Gemini as Gemini API

    Admin->>Web: Selects PDF, clicks Upload
    Web->>API: POST /admin/uploads (multipart)
    API->>DB: reconcile_stale_jobs(ExtractionJob)
    API->>API: validate magic bytes, size
    API->>Storage: put_bytes(uploads/{id}/source/{filename})
    API->>DB: INSERT uploads (status=uploaded)
    API->>DB: INSERT extraction_jobs (status=queued)
    API->>Queue: extract_upload.delay(upload_id, job_id)
    API-->>Web: 201 UploadResponse

    Queue->>Worker: extract_upload(upload_id, job_id)
    Worker->>DB: job.status=running, upload.status=processing
    Worker->>Storage: get_bytes(source PDF)
    Worker->>Worker: renderer.render_all() -> N page PNGs (PyMuPDF)
    Worker->>DB: job.pages_total, upload.page_count
    Worker->>Worker: read_declared_topics(page 1 text layer)

    par For each page (run_concurrent, max_workers=5)
        Worker->>Storage: put_bytes(uploads/{id}/pages/page-NNNN.png)
        Worker->>Gemini: generate_content(page PNG, EXTRACTION_SYSTEM_PROMPT)
        Note over Worker,Gemini: model fallback (429/404) + key rotation inside generate_with_fallback
        Gemini-->>Worker: PageExtraction (questions[])
        Worker->>Worker: _validate_question_structure() per question
        Worker->>Worker: on empty/invalid: raise -> run_concurrent retries page (max 2)
    end

    loop As each page result arrives (main thread only)
        Worker->>Worker: assign_question_crops() via crop_provider chain
        Worker->>Storage: put_bytes(uploads/{id}/crops/pNNNN-qNNNN.png)
        Worker->>DB: INSERT questions (status=pending_review), INSERT options
        Worker->>DB: UPDATE extraction_jobs (pages_done, questions_extracted, last_progress_at)
    end

    Worker->>Worker: suspicious-page pass (count < 0.5x median -> re-extract, replace if better)
    Worker->>Worker: build_report() (quality_report.py)
    Worker->>DB: UPDATE extraction_jobs (status, quality_report), UPDATE uploads (status=extracted)
    opt auto_chain_classification or auto_chain_unified
        Worker->>DB: INSERT classification_jobs / unified_ai_jobs (queued)
        Worker->>Queue: classify_questions.delay(...) / process_unified.delay(...)
    end

    Note over Admin,Gemini: From here, each stage is normally Admin-triggered via its Upload-detail panel button

    Admin->>Web: Click "Run Classification" (or Unified)
    Web->>API: POST /admin/classification-jobs {upload_id}
    API->>DB: reconcile_stale_jobs, INSERT classification_jobs (queued)
    API->>Queue: classify_questions.delay(job_id)
    Queue->>Worker: classify_questions(job_id)
    Worker->>DB: select_unclassified (subject IS NULL)
    par run_concurrent over questions
        Worker->>Gemini: generate_content(stem+options, CLASSIFICATION_SYSTEM_PROMPT)
        Gemini-->>Worker: QuestionClassification
    end
    loop per result (main thread)
        Worker->>DB: UPDATE questions (subject, chapter, topic, difficulty, classification_confidence, confidence_score, extra)
        Worker->>DB: UPDATE classification_jobs (questions_done, last_progress_at)
    end
    opt auto_chain_answer_key
        Worker->>Queue: generate_answer_keys.delay(...)
    end

    Admin->>Web: Click "Run Answer Key"
    Web->>API: POST /admin/answer-key-jobs {upload_id}
    API->>Queue: generate_answer_keys.delay(job_id)
    Queue->>Worker: generate_answer_keys(job_id)
    Worker->>DB: select_unanswered (answer_key_confidence IS NULL)
    par run_concurrent: fetch crops
        Worker->>Storage: get_bytes(question crop)
    end
    par run_concurrent: generate answers
        Worker->>Gemini: generate_content(crop image + text, ANSWER_KEY_SYSTEM_PROMPT)
        Gemini-->>Worker: AnswerKeyResult
    end
    loop per result
        Worker->>DB: UPDATE options.is_correct (by position), UPDATE questions (answer_key_confidence, confidence_score, extra)
        Worker->>DB: UPDATE answer_key_jobs
    end
    opt auto_chain_validation
        Worker->>Queue: validate_questions.delay(...)
    end

    Admin->>Web: Click "Run Validation"
    Web->>API: POST /admin/validation-jobs {upload_id}
    API->>Queue: validate_questions.delay(job_id)
    Queue->>Worker: validate_questions(job_id)
    Worker->>DB: select_unvalidated (validation_confidence IS NULL)
    par run_concurrent: fetch crops + validate
        Worker->>Storage: get_bytes(question crop)
        Worker->>Gemini: generate_content(crop image + text+classification, VALIDATION_SYSTEM_PROMPT)
        Gemini-->>Worker: QuestionValidationResult
    end
    loop per result
        Worker->>DB: UPDATE questions (validation_confidence, confidence_score, extra.validation)
    end

    Note over Admin,Gemini: OR, instead of the three steps above, in one shot:
    Admin->>Web: Click "Run Unified AI Processing"
    Web->>API: POST /admin/unified-jobs {upload_id}
    API->>Queue: process_unified.delay(job_id)
    Queue->>Worker: process_unified(job_id)
    Worker->>DB: select_unprocessed (subject IS NULL)
    par run_concurrent: fetch crops + process
        Worker->>Storage: get_bytes(question crop)
        Worker->>Gemini: generate_content(crop image + text, UNIFIED_SYSTEM_PROMPT)
        Gemini-->>Worker: UnifiedAIResult (classification+answer_key+self_validation)
    end
    loop per result
        Worker->>DB: UPDATE questions + options (all fields, as above), UPDATE extra.validation
        alt confidence_score < unified_second_validation_threshold (0.90)
            Worker->>Gemini: validate_question() [independent second pass, reusing crop bytes]
            Gemini-->>Worker: QuestionValidationResult
            Worker->>DB: UPDATE questions.extra.validation (second_pass=true, overwrites self-check)
        end
    end

    Admin->>Web: Opens Review Queue (sorted confidence_score ASC)
    Web->>API: GET /admin/questions?status=pending_review
    API->>DB: SELECT ... ORDER BY confidence_score ASC
    API-->>Web: PaginatedQuestions (with needs_priority_review flags)
    Admin->>Web: Opens one question, reviews crop image + AI notes
    Web->>API: GET /admin/questions/{id}
    API->>Storage: presigned_url(source_page_image_url)
    API-->>Web: QuestionDetailResponse (image_url, all confidences, all *_notes)
    opt Admin edits content
        Admin->>Web: Edits stem/options/classification
        Web->>API: PATCH /admin/questions/{id}
        API->>DB: UPDATE questions/options
    end
    Admin->>Web: Clicks Approve
    Web->>API: POST /admin/questions/{id}/approve
    API->>API: check any option.is_correct == true
    alt no correct option marked
        API-->>Web: 400 no_correct_option
    else has correct option
        API->>DB: UPDATE questions SET status='approved'
        API-->>Web: 200 QuestionDetailResponse (status=approved)
    end
    Note over DB: Question is now available to the (Phase 4) test-generation service
```

---

## 15. Architecture Diagram

```mermaid
flowchart TB
    subgraph Client
        Admin[Admin user]
    end

    subgraph Frontend["apps/web (Next.js)"]
        UI["Admin Review UI<br/>/admin/upload, /admin/uploads/[id]<br/>/admin/questions, /admin/questions/[id]<br/>/admin/bulk-approve"]
    end

    subgraph Backend["apps/api (FastAPI)"]
        Router["app/admin/router.py<br/>uploads, jobs, questions endpoints"]
        Storage_mod["app/core/storage.py"]
        Config["app/core/config.py<br/>(model chains, keys, flags)"]
        JobsMod["app/core/jobs.py<br/>reconcile_stale_jobs"]
        Pipeline["app/ai_pipeline/*<br/>extractor, classifier, validator,<br/>answer_key, unified, gemini_router,<br/>confidence, crop_provider, quality_report"]
    end

    subgraph Async["Async processing"]
        Redis[("Redis / Upstash<br/>Celery broker + result backend")]
        Worker["Celery worker<br/>workers/tasks.py<br/>(--pool=solo on Windows)"]
    end

    subgraph SupabasePlatform["Supabase"]
        PG[("Postgres DB<br/>uploads, questions, options,<br/>*_jobs, ai_usage_events")]
        SupaStorage[("Supabase Storage<br/>uploads/{id}/source|pages|crops")]
        Auth[("Supabase Auth<br/>JWKS verification")]
    end

    subgraph External
        GeminiAPI["Google Gemini API<br/>(vision + reasoning models,<br/>multi-key pool)"]
    end

    Admin -->|HTTPS| UI
    UI -->|"fetch (lib/api.ts)"| Router
    Router -->|verifies JWT via JWKS| Auth
    Router --> Storage_mod
    Router --> JobsMod
    Router -->|SQLAlchemy| PG
    Router -->|".delay(...)"| Redis
    Storage_mod -->|"put_bytes/get_bytes/presigned_url"| SupaStorage

    Redis -->|task dispatch| Worker
    Worker -->|SQLAlchemy| PG
    Worker --> Storage_mod
    Worker --> Pipeline
    Pipeline -->|generate_with_fallback| GeminiAPI
    Pipeline -->|"records AiUsageEvent"| PG
    Worker -.->|"chains next job\n(auto_chain_* flags)"| Redis

    Config -.->|model lists, thresholds, flags| Pipeline
    Config -.->|API keys, concurrency| Pipeline

    classDef store fill:#e8f0fe,stroke:#4285f4;
    class PG,SupaStorage,Redis store;
```

**Relationships worth calling out explicitly**:
- The **frontend never talks to Celery, Redis, Supabase Storage, or Gemini directly** — it only ever calls the FastAPI admin router; every other hop is server-side.
- **Celery worker and FastAPI app are two separate OS processes** sharing the same codebase and the same Postgres database, coordinated only through Redis (task queue) and Postgres (job-row state) — there is no direct process-to-process call between them.
- **Gemini is reached only from inside `app/ai_pipeline/gemini_router.py`** — no other file in the codebase imports `google.genai` directly except the five stage modules that call `generate_with_fallback`.
- **Supabase serves three distinct roles** (Auth, Postgres, Storage) that happen to be one hosted platform today but are accessed through three independent client surfaces in the code (`app/core/security.py`'s JWKS verification, SQLAlchemy's `database_url`, `app/core/storage.py`'s Supabase Storage client) — nothing assumes they're the same product, which is exactly what makes the documented future swap to R2 (storage only) or a different DB host straightforward.

---

## 16. File Mapping

### Core pipeline (`apps/api/app/ai_pipeline/`)
| File | Responsibility |
|---|---|
| `prompts.py` | Every system/user prompt for extraction, classification (single + batch), validation, answer-key, and unified processing. The single source of truth for what the model is actually told. |
| `schemas.py` | Provider-neutral structured-output contracts (`ExtractedQuestion`, `QuestionClassification`, `QuestionValidationResult`, `AnswerKeyResult`, `BatchClassificationResult`, `UnifiedAIResult`) — what every AI call is constrained to return. |
| `extractor.py` | Vision-first page extraction: builds the Gemini-safe "wire" schema (works around the `additionalProperties` restriction), calls `generate_with_fallback`, converts back to the real schema, plus `ExtractionQualityError`/`_validate_question_structure` (semantic QA) and `read_declared_topics`. |
| `classifier.py` | Subject/chapter/topic/difficulty classification, unbatched (`classify_question`) and batched (`classify_questions_batch`) paths. |
| `answer_key.py` | Determines the correct option for a question with no printed answer key, using its crop image. |
| `validator.py` | Independent re-check of an already-extracted/classified question against its crop (question/classification/diagram correctness). |
| `unified.py` | The single-call classify+answer+self-validate stage; composes the three schemas above verbatim into `UnifiedAIResult`. |
| `gemini_router.py` | **The** shared Gemini call layer — `generate_with_fallback`, `GeminiKeyPool`, usage-event recording. Every AI call in the pipeline funnels through here. |
| `gemini_pricing.py` | Static per-model USD pricing table + `estimate_cost_usd`, used only for cost recording on `AiUsageEvent`. |
| `confidence.py` | All scoring logic (`score_question`, `score_validation`, `score_answer_key`, `compute_overall_confidence`) and the `REVIEW_PRIORITY_THRESHOLD` constant. |
| `crop_provider.py` | Per-question crop extraction — the embedded-image provider, the provider-chain interface (`CROP_PROVIDERS`), and safety-first crop-to-question assignment. |
| `quality_report.py` | Read-only, on-demand-or-automatic report: coverage %, missing question numbers, zero-yield pages, table/diagram/low-confidence failure lists. |
| `renderer.py` | PDF → page-image rendering (PyMuPDF) and raw text-layer extraction (cross-check signal only). |
| `classification_service.py` | Orchestrates classification: selection, concurrency, batched/unbatched dispatch, persistence. |
| `answer_key_service.py` | Orchestrates answer-key generation: selection, concurrent crop fetch + generation, persistence. |
| `validation_service.py` | Orchestrates validation: selection, concurrent crop fetch + validation, persistence. |
| `unified_service.py` | Orchestrates unified processing: selection, concurrent crop fetch + processing, confidence-gated second validation pass, persistence. |
| `usage_models.py` | `AiUsageEvent` ORM model — one row per real Gemini API attempt (success or failure), the cost/usage ledger. |

### Workers & orchestration
| File | Responsibility |
|---|---|
| `apps/api/workers/tasks.py` | Every Celery task entrypoint (`extract_upload`, `classify_questions`, `generate_answer_keys`, `validate_questions`, `process_unified`, `health_check`) — thin wrappers around the `*_service.py` logic plus the auto-chaining glue between stages. Also owns `_persist_question`/`_persist_page_result` (extraction's only DB-write code) and the suspicious-page pass. |
| `apps/api/workers/celery_app.py` | Celery app config — broker/backend, `task_acks_late`, time limits, Upstash-specific quota hygiene (`worker_send_task_events=False`, `visibility_timeout`). |
| `apps/api/app/core/parallel.py` | `run_concurrent` — the one bounded-concurrency executor every stage uses. |
| `apps/api/app/core/jobs.py` | `reconcile_stale_jobs` — stale "running"/"queued" job detection and recovery to `paused`. |
| `apps/api/app/core/db.py` | SQLAlchemy engine/session setup, `commit_with_retry` (transient dropped-connection retry). |
| `apps/api/app/core/config.py` | All tunables: model chains, API keys, DPI settings, concurrency, auto-chain flags, batching, thresholds. |
| `apps/api/app/core/storage.py` | Supabase Storage wrapper — `put_bytes`/`get_bytes`/`presigned_url`, key-builder functions, transient-error retry. |

### Data model (`apps/api/app/questions/`)
| File | Responsibility |
|---|---|
| `ingestion_models.py` | `Upload`, `ExtractionJob` ORM models. |
| `models.py` | `Question`, `Option` ORM models — the polymorphic question schema itself. |
| `classification_models.py` | `ClassificationJob`. |
| `validation_models.py` | `ValidationJob`. |
| `answer_key_models.py` | `AnswerKeyJob`. |
| `unified_ai_models.py` | `UnifiedAIJob`. |

### Admin API (`apps/api/app/admin/`)
| File | Responsibility |
|---|---|
| `router.py` | Every admin HTTP endpoint: upload creation/listing, all four+one job-creation/listing/detail endpoints, stale-job reconciliation, question list/detail/update/approve/reject, bulk-approve. |
| `schemas.py` | Every request/response Pydantic model for the above. |

### Frontend (`apps/web/src/app/admin/`)
| File | Responsibility |
|---|---|
| `upload/page.tsx`, `upload/multi-upload-form.tsx` | Multi-PDF upload UI. |
| `uploads/[id]/page.tsx` | Upload detail: job history, page/question counts, links to trigger each stage. |
| `uploads/[id]/classification-panel.tsx`, `answer-key-panel.tsx`, `validation-panel.tsx`, `unified-panel.tsx` | Per-stage "run this job" buttons + live progress polling for that upload. |
| `questions/page.tsx`, `questions/filter-bar.tsx` | The global confidence-gated review queue with subject/chapter/topic/difficulty/status/search filters. |
| `questions/[id]/page.tsx`, `question-editor.tsx` | Single-question review: crop image, all AI notes/confidences, inline edit, approve/reject actions. |
| `bulk-approve/page.tsx`, `bulk-approve-form.tsx` | The explicit dry-run-then-confirm bulk approval UI. |

---

## 17. Improvement Opportunities

*(Observations only — nothing below is implemented; this is a read of the current implementation, not a plan.)*

**Current strengths**
- The "honest failure over confident guess" philosophy is genuinely load-bearing, not just prompt decoration — it's reinforced independently at the prompt level, the schema level (structural validation), the scoring level (deterministic caps on top of self-reported confidence), and the workflow level (mandatory human approval, no exceptions).
- The item-level retry / model-fallback / key-rotation / job-reconciliation stack is unusually thorough for a project this size, and every layer is backed by a *specific, named, real production incident* in `Memory.md` rather than defensive programming against hypotheticals — which also means the retry conditions are precise (exact error codes) rather than broad catch-alls that could mask real bugs.
- Resumability-by-selection-query (`WHERE column IS NULL`) is a simple, robust pattern that gets idempotency, resumability, and "re-run costs nothing extra" all from one design choice, with no separate checkpoint/offset state to keep in sync.
- The crop-assignment safety design (exact-match-only, full-page fallback) correctly prioritizes "never wrong" over "always populated," which matters a lot for a product whose value proposition is a trustworthy question bank.
- Provider-neutral schemas (`schemas.py`) versus provider-specific wire formats (extractor.py's private `_Wire*` models) cleanly isolate Gemini's two structured-output quirks (`additionalProperties`, exclusive bounds) so a future provider swap (back to OpenAI, per `Architecture.md`'s long-term plan) shouldn't require touching the pipeline's actual data contracts.

**Current weaknesses**
- **Declared-topics context doesn't reach classification or unified processing today**, despite the prompt functions (`classification_user_prompt`, `unified_user_prompt`) already accepting a `declared_topics` parameter — every call site in `classification_service.py`/`unified_service.py` passes `None`. The paper's own "Topics Covered" table (a documented high-confidence signal) is currently used only during extraction.
- **No cost/quota budgeting or circuit breaker** — the pipeline will happily keep cascading through every model and every key until the entire pool is exhausted, with no way to cap spend or pause proactively before that point; the only visibility is after-the-fact, via querying `ai_usage_events`.
- **`ai_pipeline_max_workers=5` is one global setting shared by every stage** — extraction (page-sized payloads, slower per-call) and classification (small text-only payloads, much faster per-call) are forced to the same concurrency ceiling, with no way to tune them independently.
- **Extraction has no job-level resumability check** the way the four later stages do (no `WHERE column IS NULL` equivalent at the whole-job level) — recovering a partially-failed extraction job relies on the suspicious-page pass (same run only) or manually invoking a standalone backfill script for specific page numbers, not on simply re-triggering the same job type.
- **`PAGE_MAX_RETRIES`/`QUESTION_MAX_RETRIES` are hardcoded local constants duplicated across five files**, not a single shared setting — a deliberate choice so far ("nobody's asked for that granularity" per multiple docstrings), but it means changing retry behavior requires a multi-file edit.
- **No end-to-end test/CI coverage is evident for the AI-calling paths themselves** (understandably, since they cost real money) — verification described in `Memory.md` is real but manual/live, and the only always-runnable check is `scripts/dryrun_pipeline.py` with stubbed AI/storage calls.

**Future optimization opportunities**
- Turning on `classification_batch_size > 1` by default once the existing benchmark tooling (`scripts/benchmark_classification_batching*.py`) has enough real data to justify it — the instrumentation to make this decision safely already exists.
- Extending the Unified stage's call-collapsing idea to fully replace the legacy trio once its second-pass-validation threshold is tuned with more production data — right now both pipelines run in parallel by design, which is correct for a verification window but is itself ongoing double-maintenance.
- A declared-topics pass-through fix (see weakness above) is a small, contained change with a clear expected accuracy benefit on papers that do declare their topics.
- Persisting per-model/per-stage success and cost aggregates (already computable from `ai_usage_events`) into a lightweight dashboard would make the "which model tier is actually worth it" question answerable without a manual SQL query.

**Scalability concerns**
- **Single long-lived DB session per job, held for the job's entire duration** (minutes to tens of minutes for a full paper) — this already required a specific transient-reconnect fix (`commit_with_retry`) for Supabase's pooler; at higher volume (many concurrent uploads/jobs) this pattern will hold more simultaneous long-lived connections against whatever the DB's connection-pool ceiling is.
- **Celery worker runs with `--pool=solo` on Windows** (explicitly required per the project's own README) — this means exactly one OS-level worker process handles all jobs serially at the Celery-task level; the concurrency this document describes (`run_concurrent`) is *within* one task's execution, not across multiple simultaneous tasks. Throughput at the job level (multiple uploads processing at once) is bounded by however many worker processes are actually run, which today is effectively one.
- **Upstash Redis bills per command**, which already shaped real configuration choices (`worker_send_task_events=False`, `--without-gossip --without-mingle --without-heartbeat`) — a higher-volume deployment would need to revisit whether a metered broker is still the right choice, or budget for it explicitly.
- **`ai_usage_events` grows one row per real API attempt, forever**, with no archival/rollup strategy evident — fine at current scale (documented at ~10K rows), worth revisiting well before it becomes a large table if usage grows substantially.

**Potential bottlenecks**
- Gemini call latency itself, not pipeline code, is the dominant cost of a full-paper run (§12) — no amount of further code-level parallelism helps once `ai_pipeline_max_workers` concurrent calls are already in flight and quota/rate limits are the binding constraint.
- The single-threaded persistence phase after each concurrent AI-call phase is a deliberate serialization point (§5) — correct and necessary given SQLAlchemy's threading constraints, but it is a real, identifiable point where wall-clock time can't be reduced by adding more worker threads.
- Free-tier quota exhaustion cascading through the *entire* model chain *and* the entire key pool before a job can even report a real failure means, in the worst case (all keys/models exhausted), a job can spend a non-trivial amount of wall-clock time working through the whole cascade before failing — there's no fast-fail short-circuit for "we already know today's quota is gone everywhere."
