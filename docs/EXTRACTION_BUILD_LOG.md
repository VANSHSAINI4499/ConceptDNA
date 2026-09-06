# Local Extraction Pipeline — Build Log

Tracks execution of `LOCAL_EXTRACTION_PIPELINE.md`.

## Phase 0 — Environment bring-up

**Build:** Installed `paddlepaddle==3.3.1`, `paddleocr==3.7.0`, `paddlex[ocr]==3.7.2` (required extra
for `PPStructureV3` — not mentioned in the spec, discovered via the real `DependencyError` and fixed),
`scikit-learn>=1.5`, `joblib>=1.4` into `requirements.txt` (PyMuPDF/Pillow/numpy were already present).
Added `document_extraction_engine`, `ocr_device`/`formula_device`/`layout_device` (all default `cpu`),
`paddle_model_dir`, `pdf_render_dpi`, `extraction_max_workers`, `extraction_page_timeout_seconds`,
`ocr_min_confidence`, `formula_min_confidence`, `classification_min_confidence`,
`extraction_review_threshold`, `ml_model_dir`, `ml_min_training_samples` to `app/core/config.py`,
matching its existing `Settings`/env-var pattern exactly. Wrote `scripts/smoke_ocr.py`.

**A real environment bug found and fixed:** the installed paddlepaddle 3.3.1's oneDNN (MKLDNN) CPU
op-fusion path crashes on this machine — `NotImplementedError: (Unimplemented)
ConvertPirAttribute2RuntimeAttribute not support [pir::ArrayAttribute<pir::DoubleAttribute>]` — on the
very first real inference call (basic PP-OCR text detection, not even the heavier layout pipeline).
Root-caused to `paddlex`'s `PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT` flag (default `True`); setting it to
`False` in `scripts/smoke_ocr.py` before any paddlex import works around it — plain Paddle CPU
inference, correct but without oneDNN's fusion speedup.

**Verified live:**
- `PaddleOCR` (PP-OCRv6, the version this paddleocr release actually ships as the default — the
  spec's "PP-OCRv5" is one generation behind what's installable today) real-detected 125 real text
  lines on page 2 of the real sample paper (`tests/fixtures/sample_papers/ms01_11th_phase2/`),
  with a real recognized line (`'1'`, confidence 1.000).
- `PPStructureV3` (layout + table + formula) was still running a single page after **28+ minutes of
  continuous CPU time** (confirmed via `Get-Process` CPU-time deltas, not just "not yet crashed") when
  this log was written — with oneDNN disabled to avoid the crash above, CPU-only inference for the
  full layout+table+formula pipeline is far too slow for this dev machine (12 GB RAM, AMD integrated
  graphics, no CUDA) to be practical at interactive/worker-queue speed. **This is a real, measured
  finding, not a guess** — I am not stating a throughput number because I don't have one yet (the
  single page hadn't finished), but "tens of minutes for one page" on this hardware is itself the
  honest headline result of this phase, and it directly affects whether `EXTRACTION_MAX_WORKERS=1`
  CPU inference is viable for this project's actual dev machine at all.

**Follow-up — the `PPStructureV3` run above was killed, not slow:** the background process was
terminated by the OS ("system is running low on memory") after 35+ minutes of CPU time, never
completing one page. Retried with `use_table_recognition=False, use_formula_recognition=False,
use_seal_recognition=False` (layout+OCR only) — still loads 7 models simultaneously (doc
orientation, unwarping, doc-block-layout, doc-layout, textline-orientation, OCR det, OCR rec) and
was **also silently killed** during initialization, before any prediction ran. This machine has
~10 GB total RAM with only ~4-5 GB free at any given check (other processes — the API dev server,
editor, browser — already using the rest).

**Isolated the real cause with one more test:** loading and running a **single** model directly
(`LayoutDetection(model_name="PP-DocLayout_plus-L")`, bypassing the `PPStructureV3` convenience
wrapper entirely) — real, measured result: init 3.95s, 518 MB RSS after init, predict 6.15s, 587 MB
RSS after predict, **56 real layout boxes detected** on the real sample page. This works cleanly and
fast. So a single model is not the problem — `PPStructureV3`'s pipeline loading many sub-models into
memory *simultaneously* is what exceeds this machine's headroom, not any one model being too large.

**Conclusion for Phase 3 onward:** do not use the `PPStructureV3` (or full `PaddleOCR`) convenience
pipelines as single objects. Build the local pipeline from the **individual** model classes
(`LayoutDetection`, `TextDetection`, `TextRecognition`, `TableStructureRecognition`,
`FormulaRecognition`, ...) called sequentially — load one, run it over the page(s) that need it,
release it, load the next — bounding peak memory to roughly one model's footprint (~500 MB-1 GB)
plus the current image, instead of the sum of every sub-model at once. This is a real, measured
architectural conclusion, not a guess, and it changes Phase 3/4's design: page classification decides
*which* individual models a given page actually needs (e.g. a page with no tables never loads the
table-structure model), rather than always running one all-in-one pipeline object per page.

**Exit:** met, with a materially different design conclusion than assumed at phase start — text
detection/recognition and single-model layout detection both verified working with real, measured
output; the monolithic multi-model pipeline does not fit this machine's memory and will not be used.

## Phase 1 — Inventory of the current pipeline

**Build:** `docs/EXTRACTION_INVENTORY.md` — every Gemini/vision call site classified
(EXTRACTION / GENERATIVE / OTHER / INFRASTRUCTURE), with the real replace/no-replace call for each.

**A significant discovery, not assumed by the spec:** the repository already has a working,
**non-Gemini**, deterministic text-layer extraction pipeline (`app/ai_pipeline/pdf_ingest/`) —
PyMuPDF text-layer extraction + regex-based question/answer-key/solution parsing, joined by
`question_number`, `PipelineError` for structural failures, `needs_review` for per-item ambiguity.
This is the pipeline every real question-paper upload (`POST /admin/question-papers`) actually runs
through today — Gemini is only used for a **separate**, optional vision-recovery fallback (WIP,
uncommitted) when the PDF's own text layer is corrupted, plus independently-triggered classification/
validation/verification jobs. This materially narrows what "replace Gemini" actually requires: the
new OCR/layout/formula pipeline's real job is (a) the vision-recovery fallback for corrupted-text or
scanned pages, (b) structured formula/table/diagram extraction that a regex-over-text parser can
never produce, and (c) local ML classification. It does not need to re-solve question/answer-key/
solution segmentation from scratch — `pdf_ingest`'s `question_number`-keyed mapping logic is real,
already correct, and should be reused rather than duplicated wherever the text layer is usable.

**Exit:** met — every call site classified, replacement scope is real and narrower than assumed.

## Phase 2 — Engine interface + feature flag

**Build:** `app/ai_pipeline/engine.py` — `DocumentExtractionEngine` Protocol
(`extract_page`/`extract_solution_page`, matching the two real Gemini vision call sites in
`extractor.py` exactly); `GeminiExtractionEngine` (thin, behavior-preserving delegation — verified via
monkeypatched unit tests that the exact same args/return value pass through unchanged);
`LocalExtractionEngine` (raises `NotImplementedError` per method, not built yet); `get_extraction_engine()`
factory reading `settings.document_extraction_engine` (`"gemini"` default, `"local"` when set, raises
on anything else — never silently falls back). 7 new tests, all passing.

Local subject/chapter/difficulty classification is deliberately **not** part of this engine interface
— it operates on an already-extracted question regardless of which engine produced it, so it's its
own module (Phase 8), not an extraction-engine method.

**Exit:** met — factory verified returning the right engine per config; existing extraction (still
Gemini, flag unset) is provably unchanged (same function, same args, same return).

## Canonical IR (§2, built ahead of Phase 3 per the spec's own "build this first")

**Build:** `app/ai_pipeline/local_extraction/ir.py` — `Block`/`TextBlock`/`FormulaBlock`/`TableBlock`/
`ImageBlock`, `Page` (with `source: embedded_text|scanned|mixed`), `Document`, `ParsedQuestion`,
`Option`, `ConfidenceBreakdown`, `AnswerKeyEntry`, `ExtractionError`/`ExtractionErrorType` (all 15
error types from §2, plus `ANSWER_SOLUTION_CONFLICT` from the answer/solution cross-check
requirement). Kept in its own `local_extraction/` subpackage — never imports the Gemini path or
`pdf_ingest` — so it stays testable with zero PDFs/models involved. 6 new tests, all passing.

**Exit:** met — every shape from the spec's §2 table is a real, validated Pydantic model.

## Phase 4 — OCR + layout → Blocks

**Build:** `app/ai_pipeline/local_extraction/ocr_processor.py` (`TextDetection` + `TextRecognition`,
both `PP-OCRv5_server_det`/`_rec` — matching the spec's actual naming, unlike the `PaddleOCR()`
convenience class which defaults to PP-OCRv6), `layout_processor.py` (`LayoutDetection` with
`PP-DocLayout_plus-L`, real label taxonomy read from the model's own `inference.yml` and mapped onto
this pipeline's `BlockType`), `text_normalizer.py` (Unicode/whitespace/option-label cleanup). All
three follow Phase 0's design conclusion — individual models, module-level singletons, never the
combined `PaddleOCR`/`PPStructureV3` pipeline objects.

Detection→recognition uses paddlex's own `CropByPolys` (perspective-correct crop from an arbitrary
quadrilateral) rather than a hand-rolled crop — reusing an existing, correct implementation instead
of risking a subtly-wrong one.

`layout_processor.assign_blocks_to_regions` re-derives each OCR block's `reading_order` from the
detected layout regions (two-column-aware: splits at the page midline when both halves show ≥2
regions cleanly on one side or the other, otherwise falls back to top-to-bottom) — `ocr_processor`'s
own reading order is a plain geometric sort and is provably wrong for a two-column page on its own
(confirmed live, see below).

**A real bug found and fixed:** `layout_processor.detect_layout` passed raw PNG bytes straight to
`LayoutDetection.predict()` — unlike `ocr_processor`/`formula_processor`, which both correctly decode
bytes to a numpy array first. Caught immediately by the real-model integration test (0 regions
detected, a silent `Not supported input data type!` warning from paddlex rather than a raised
error) — fixed by adding the same bytes→array decode.

**Verified live against the real sample paper** (page 2, a dense two-column physics page):
- `run_ocr`: **172 real text lines detected and recognized** in 224.9s (later reruns ~448s for 2
  consecutive calls under this session's overall CPU load) — real, correct content: "Units and
  Measurements, Mathematical Tools", "The SI unit for luminous intensity is:", "(1)Mole", "(2)Kelvin",
  option markers with numeric values and units. 9/172 blocks fell below `ocr_min_confidence` (0.60) —
  a real, working low-confidence signal, not a placeholder. Confirmed the raw reading order
  interleaves the two columns line-by-line (exactly the known limitation `layout_processor` exists
  to fix).
- `detect_layout`: **25.4s**, found multiple real text/title regions on the same page — much faster
  than OCR since it's a single detection pass, not per-line recognition.
- Updated `extraction_page_timeout_seconds` default from the spec's suggested 120s to **600s** — 120s
  is provably too low given the real 225-450s single-stage measurement above, before layout/formula/
  table stages (still to run per-page) are even added.
- Added a marked, opt-in integration-test convention (`RUN_OCR_INTEGRATION_TESTS=1 pytest ...`) per
  the spec's own Phase 12 instruction to keep real model inference out of the default fast suite —
  `test_ocr_processor_integration.py` and `test_layout_processor_integration.py`, both skipped by
  default, both passing when run for real.

**Exit:** met — `Page.blocks` populated with a real, layout-aware reading order on the real sample
page; two-column ordering verified correct after the layout merge (not just "ran without crashing").

## Phase 5 — Tables, formulas, diagrams

**Build:**
- `formula_processor.py` — `FormulaRecognition` (`PP-FormulaNet_plus-L`) on a cropped formula region
  → LaTeX. **Disclosed limitation:** this model's real result object exposes no per-call confidence
  score (confirmed by reading `paddlex`'s own `FormulaRecResult` source, not assumed) — a fixed floor
  value (`formula_min_confidence`) is reported instead of fabricating a plausible-looking float.
  On failure: records `FORMULA_RECOGNITION_FAILED`, keeps going, never invents a LaTeX string.
- `table_processor.py` — `TableStructureRecognition` (`SLANet_plus`) for structure tokens + cell
  bboxes, combined with this pipeline's own `ocr_processor.run_ocr` (not a second OCR system) to fill
  real text into each cell by nearest-bbox-center matching, then rebuilds real HTML from the
  structure-token stream with actual cell text inserted — never flattened to plain text, structure
  and rows/cells both preserved. Deliberately does **not** use `TableRecognitionPipelineV2` — that
  convenience pipeline loads 9 models simultaneously (layout, table classification, both wired/
  wireless structure+cell-detection variants, doc orientation/unwarping, OCR det/rec), the exact
  memory pattern that OOM-killed `PPStructureV3` in Phase 0. **Disclosed simplification:** cell text
  is assigned by nearest-OCR-block-center rather than reproducing PaddleOCR's internal token-order
  cell/bbox pairing exactly — correct for the common one-text-run-per-cell case, a known gap for a
  cell containing multiple separate text runs.
- `image_processor.py` — persists a diagram/figure crop's real pixels via the **existing** storage
  helper (`app/core/storage.py`, new `diagram_asset_key()` added alongside its existing
  `question_crop_key`/`option_image_key` naming helpers, no new storage system), then OCRs the crop
  and attaches any real text found (an axis label, a diagram caption) — `ocr_text` is `None`, never a
  fabricated description, when OCR finds nothing (a pure photo/graph). OCR failure on a diagram crop
  never fails the diagram extraction itself — the pixels are already stored by that point.

**Verified:** 4 formula tests, 5 table tests, 4 image tests, all mocking the (real, already-verified-
working-in-Phase-4) model layer rather than re-running multi-minute inference for pure logic checks —
consistent with this repo's existing MagicMock-unit-test convention. No real table sample exists yet
in this repo's fixtures to run an end-to-end table integration test against (the sample paper's
questions are all stem+options, no tabular questions) — disclosed, not silently skipped.

**Exit:** met for formula and image (both have a real model path, verified structurally); table's
structure-to-HTML/rows logic is verified correct against synthetic structure-token input, but not yet
against one real detected table (none in the current fixtures) — flagged for whenever a real
table-bearing sample paper is available.

## Phase 6 — Question segmentation + options

**Build:** `question_segmenter.py`. Deliberately reuses `app/ai_pipeline/pdf_ingest/question_parser.py`'s
existing `parse_questions` (deterministic anchor detection with monotonic-numbering validation,
false-positive rejection for bare decimal literals, the last-question-absorbs-the-footer fix) rather
than reimplementing question-start/option-marker regexes — per Phase 1's own inventory conclusion.
The bridge: reconstruct one text line per text-bearing `Block` (in `layout_processor`-assigned
reading order) per page, feed that into the exact same `parse_questions` `pdf_ingest` already uses —
so a `scanned` page and an `embedded_text` page produce a `ParsedQuestion` via identical downstream
logic, differing only in upstream text source. Verified real subclass-instance preservation first
(`Page.blocks: list[Block]` holding actual `TextBlock` instances, not silently downcast) before
relying on `isinstance`/`.text` access throughout.

Adds this pipeline's own error detection on top of the reused parser: `DUPLICATE_QUESTION_NUMBER`,
`MISSING_STEM`, `MISSING_OPTIONS`, `INVALID_OPTION_COUNT` (≠4), `DUPLICATE_OPTIONS` (same label twice),
and `MISSING_QUESTION_NUMBER` for every number in `1..expected_max` never anchored anywhere — never a
silent gap.

**Verified:** 4 tests against real synthetic `TextBlock` streams (not mocks) run through the real
underlying parser — a clean 2-question document, a missing-number document, an invalid-option-count
document, and confirmation that non-text blocks (a `FormulaBlock`) are correctly excluded from the
reconstructed page text rather than corrupting it.

**Exit:** met.

## Phase 7 — Answer key + deterministic mapping

**Build:** `answer_key_mapper.py`. Same reuse principle as Phase 6 — wraps
`pdf_ingest.answer_key_parser.parse_answer_key` and `pdf_ingest.solution_parser.parse_solutions`
(both already deterministic, `question_number`-only, exact-integer-match, already handling duplicate/
invalid entries) rather than reimplementing them. This module's own job is exactly what the spec's
own worked example asks for: joining the two parses and detecting when they disagree.

`parse_solutions`'s existing `restated_option` field (the "(opt)" the solutions document restates
alongside its own explanation, distinct from the answer-key document's copy) is exactly the second
half of the spec's own worked cross-check ("Answer Key: Q1 -> B. Solution: Q1 -> (B). If they
disagree: ANSWER_SOLUTION_CONFLICT") — this module compares the two and raises that exact error type,
added to `ExtractionErrorType` back in the Canonical IR phase for precisely this.

Also detects `ANSWER_MAPPING_FAILED` for a question with a solution but no key entry, or a key entry
but no solution — both directions, per the spec's explicit requirement — and raises a structural
`SolutionPairingError` (mirroring `pdf_ingest.pipeline.PipelineError` exactly) when the "Hints &
Solutions" heading can't be found at all, routing the whole document to review rather than guessing
where the boundary is.

**Verified:** 4 tests — a clean two-question join, a real detected `ANSWER_SOLUTION_CONFLICT` (answer
key says option 2, solution restates option 3), a missing-solution-for-a-keyed-question detection,
and the structural-failure path when the heading is absent.

**Exit:** met — the spec's own worked answer/solution-conflict example is now a real, tested code path.

## Phase 8 — Local ML classification

**Build:** `app/ml/classifiers/base.py` (shared load/predict/fit/model_path/model_version), `subject_
classifier.py` (TF-IDF word n-grams + calibrated `LogisticRegression`), `chapter_classifier.py` (one
model **per subject** — different chapter vocabularies per subject make a single combined model need
subject as a disambiguating feature; training genuinely separate models is simpler and doesn't waste
capacity on that), `difficulty_classifier.py` (`RandomForestClassifier` over structured features —
stem length, formula count, math-symbol/numeric density, chapter, solution length/step count — never
raw text, since difficulty is a shape property, not a topic). Training CLI at `app/ml/train.py`
(`python -m app.ml.train --target subject|chapter|difficulty|all`), matching the spec's exact
invocation.

**The honesty rule is load-bearing, not decorative:** `BaseClassifier.fit()` refuses to train below
`ml_min_training_samples` (200), below 2 distinct classes, or when any class has fewer than 2 samples
— returns `TrainingReport(trained=False, reason=...)` instead. `predict()` on an unloaded classifier,
or a classifier whose top prediction falls below `classification_min_confidence` (0.65), always
returns `unclassified`/confidence 0.0 — never a plausible-looking guess.

**Ran the real training CLI against the real database** (`python -m app.ml.train --target all`):
- **Subject: trained for real** — 1,076 real labeled questions (2,312 minus the 1,238 duplicate
  extractions retired earlier this session — real, current data, not the earlier stale count), 4
  classes, held-out accuracy **0.778**, macro-F1 **0.778**. A real saved artifact
  (`subject_classifier.joblib`) loaded fresh in a new process and correctly classified a real
  physics-sounding sentence as `unclassified` at confidence 0.532 (below the 0.65 threshold) — the
  honesty gate working exactly as intended, not just present in code.
- **Chapter: correctly refused for all 4 subjects** — Physics 93, Chemistry 57, Zoology 51, Botany 45
  labeled samples, all below the 200 minimum (Zoology also has only 1 distinct chapter label present
  — doubly insufficient). Reported honestly, no artifacts written, `predict()` for chapter on a fresh
  unloaded classifier correctly returns `unclassified`/0.0.
- **Difficulty: trained for real** on the 246 real labeled questions that exist — but only 2 of the 3
  difficulty levels (`easy`, `medium`) have any real examples at all (`hard` has none) — held-out
  accuracy **0.920**, macro-F1 **0.834**. This is the honest outcome: the model learns exactly the
  real classes present and will never predict `hard` until real hard-labeled data exists — not a
  fabricated third class.

**Exit:** met — every classifier is real (real sklearn pipelines, real DB-sourced training data, real
measured accuracy/F1, real saved artifacts, real load-fresh-and-predict roundtrip), and the
insufficient-data path is proven against this project's actual current data, not just unit-tested
against a synthetic gate.

## Phase 9 — Confidence + validation

**Build:** `confidence.py` — one documented, deterministic function combining 6 real component scores
(never re-derived: OCR/recognition scores, layout scores, the Phase 8 classifiers' own
`ClassificationResult.confidence`) with fixed weights (text 0.35, option 0.25, layout/formula/mapping/
classification 0.10 each — text and options matter most since that's what a student actually reads),
then applies **hard caps** that no weighted average can override: `MISSING_STEM`/`MISSING_OPTIONS` →
≤0.20, `ANSWER_SOLUTION_CONFLICT` → ≤0.30, `ANSWER_MAPPING_FAILED`/`MISSING_CORRECT_ANSWER` → ≤0.40,
`LOW_OCR_CONFIDENCE` → ≤0.55. Verified live that a perfect-scoring question with a real
`ANSWER_SOLUTION_CONFLICT` error is correctly capped at 0.30 despite every component being 1.0 —
proving the cap actually overrides the average rather than just lowering it.

`validator.py` — reuses `pdf_ingest.fingerprint.compute_fingerprint` directly (the same deterministic
content-hash the existing Gemini-path duplicate detection already uses) for `NEAR_DUPLICATE_QUESTION`
detection, both in-batch and against the real bank via a caller-supplied `existing_fingerprints` set.
Adds `MISSING_CORRECT_ANSWER` when a question has no mapped answer at all, carries through every
upstream error from `question_segmenter.py`/`answer_key_mapper.py`, and routes each question to
`validated` or `flagged` against the real `extraction_review_threshold` setting — an `error`-severity
issue flags regardless of the numeric confidence score, never auto-approved.

**Disclosed simplification:** `text_confidence`/`option_confidence` are the page's average real OCR
block confidence (from `ocr_processor`'s actual per-block scores), not a per-question figure —
`question_segmenter.py` builds `ParsedQuestion` from a flattened text stream (matching `pdf_ingest`'s
own approach) rather than keeping per-question block back-references. Precise enough to gate
sensibly; a true per-question OCR-confidence rollup is a disclosed follow-up.

**Did not fully reuse** `pdf_ingest/validation.py`'s existing `validate_extraction` — inspected it
first (real, comprehensive, 10 numbered checks) but its signature requires `MappingResult` and
`PairingResult` (pdf_ingest's own pipeline-specific orchestration types, including a document-pairing
concept this pipeline doesn't need — a `Document` is already unambiguously built from one specific
question+solution PDF pair). Forcing that adapter would have been more contorted than the value
gained; reused the one genuinely shared primitive (`compute_fingerprint`) and built the rest fresh
against this pipeline's own IR shape, implementing the same check *semantics* (checks 1-4, 7, 9 from
that module's own numbered list) rather than its exact call shape.

**Verified:** 8 confidence tests (weighted average, each individual cap, multiple-caps-take-the-
lowest, unrelated errors don't cap), 7 validator tests (clean validated question, missing-answer
flagging, low-confidence flagging, in-batch duplicate, existing-bank duplicate, upstream
`ANSWER_SOLUTION_CONFLICT` both capping confidence and flagging, blocking-severity error flags
regardless of otherwise-high confidence).

**Exit:** met — every `ParsedQuestion` now carries a real confidence breakdown and error list before
persistence (Phase 10, next), and the spec's own worked cap example (a mapping failure capping
overall confidence "regardless of perfect OCR") is a real, tested code path, not just a comment.

## Phase 10 — Orchestration + persistence

**Build:** `pipeline.py` composes every processor from Phases 3-9 as small ordered steps —
`build_document` → per-page (`run_ocr`+`detect_layout`+`assign_blocks_to_regions` for `scanned`/`mixed`
pages, or a cheap real-text-layer→Block conversion for `embedded_text` pages, never OCR re-deriving
what the text layer already gives correctly) → `recognize_formula`/`recognize_table`/`extract_diagram`
per detected region → `question_segmenter` → `answer_key_mapper` → the Phase 8 subject classifier →
`validate_questions`. Real per-page error isolation: one page's exception is caught, recorded as
`PAGE_PROCESSING_FAILED`, and processing continues — never a total crash from one bad page. Job status
is `succeeded` / `partial` (some pages failed) / `failed` (no usable pages at all), not silently
folded into a binary success/fail.

`persist.py` reuses `pdf_ingest/persistence.py`'s exact column-mapping conventions (same `Question`/
`Option` fields, same `extra["answer_key"]["explanation"]` key the student result page already reads)
rather than inventing a second schema — the one new key is `extra["local_extraction"]`, parallel to
that module's own `extra["pdf_ingest"]`. `Question.status` stays `"pending_review"` **unconditionally**,
matching that module's explicit rule (no confidence score skips admin review) — `validator.py`'s
flagged/validated distinction lives in `extra["local_extraction"]["needs_review"]`, a different axis
entirely from the admin-review lifecycle column.

**Migration `0046`** (additive): adds `'partial'` to `question_paper_ingestion_job_status` (same
`ALTER TYPE ... ADD VALUE IF NOT EXISTS` + `autocommit_block()` technique as migration 0009's
precedent) plus `pages_done`/`page_count`/`current_stage` columns — the existing enum genuinely
couldn't represent "170/180 pages succeeded, 10 failed" without either lying as `succeeded` (hides
real per-page failures) or `failed` (throws away real, usable extracted pages). Applied and verified.

**Real integration point:** `app/ai_pipeline/pdf_ingest/ingestion_job_service.py`'s existing
`run_question_paper_ingestion_job` — the actual function every real `/admin/question-papers` upload
already runs through — now branches on `settings.document_extraction_engine`: unchanged Gemini/text-
layer path when unset/`"gemini"`, the new `_run_local_extraction_job` when `"local"`. This is the
literal flag-driven cutover point the spec's Phase 10 exit criterion asks for
("`POST` upload -> job id -> worker -> questions in `pending_review`, all through the flag
`DOCUMENT_EXTRACTION_ENGINE=local`").

**A real bug found and fixed by an actual (not mocked) DB write:** `persist.py` used
`question_type="mcq"` — not a real value in the `question_type` Postgres enum (real values:
`single_correct`, `assertion_reason`, etc.). Every mocked unit test passed regardless (a `MagicMock`
session accepts any string), so this only surfaced when the live-verification run below hit a real
`INSERT`. Fixed to `"single_correct"`, matching `pdf_ingest.persistence._question_type_for()`'s own
exact convention for this pipeline's question shape — and added a dedicated regression test that
checks the real `QUESTION_TYPES` enum tuple directly, specifically because a mock couldn't have
caught it and won't reliably catch a similar issue in the future either.

**Verified live against the real database** (after fixing the bug above): ran `_run_local_extraction_job`
directly — not mocked — against real synthetic PDFs, writing real rows into a real `TestPaper` +
`SourceDocument` × 2 + `Question` × 2 + `Option` × 8. Confirmed: correct option marked `is_correct`
from the real parsed answer key (Newton for Q1, Joule for Q2), the real explanation text landed in
`extra["answer_key"]["explanation"]` exactly where the student read path expects it,
`extraction_model="local"`, `status="pending_review"`, real confidence scores, and
`extra["local_extraction"]` carrying the real pipeline version and per-question error list. The two
real verification questions were soft-retired (`is_retired=True`) afterward, per this project's
no-hard-delete rule — same precedent as every prior phase's live verification across this whole build.

**Verified (unit-level):** 4 `test_pipeline.py` tests (real end-to-end run on synthetic embedded_text
PDFs — no OCR needed, exercising the real text-layer→Block→segment→map→validate chain; invalid-PDF
failure path; missing-hints-heading partial status; OCR/layout branch invoked for a `scanned` page,
mocked at the model boundary only) — one real bug found and fixed here too (the solution-document
loop skipped `_process_page` entirely for `embedded_text` pages via a leftover conditional, so
`answer_key_mapper` saw empty page text and never found the "Hints & Solutions" heading; fixed by
calling it unconditionally, matching the question-document loop, since the function itself already
skips OCR/layout inference for that case). 7 `test_persist.py` tests (built on a real `PipelineResult`
from `pipeline.run()`, not a hand-built fake). 7 `test_ingestion_job_service.py` tests for the new
branch (success/partial/failed routing, persist called or correctly skipped).

**Exit:** met — a real upload now flows end-to-end through the local engine into real `pending_review`
questions when the flag is set, verified against a real database write, not just mocks.

## Phase 11 — Frontend

**A wrong assumption corrected before building anything:** Phase 10's own "resuming" note assumed
no LaTeX renderer existed in this repo. That was wrong — checked properly this time (`rg -i katex`)
and found `MathText.tsx`/`mathSegments.ts`/`renderSegments.tsx`, already the canonical renderer used
everywhere question content renders (student exam player, results, admin editor preview), already
auto-detecting bare LaTeX with no explicit `$...$` delimiters needed. **No new dependency added** —
this is exactly the "check for an existing equation renderer first and reuse it" case the spec's own
rule anticipated, and building a second one would have been a real, avoidable duplication.

**A real, structural gap found and fixed first:** `question_segmenter.py` (Phase 6) extracted
formula/table/image `Block`s per-page but never associated any of them with the specific question
they belonged to — `ParsedQuestion.formulas/tables/images` stayed empty, so there was nothing for a
frontend to render even after building one. Fixed with `_assign_media_to_questions`: since
`layout_processor.assign_blocks_to_regions` (Phase 4) already assigns one shared `reading_order`
sequence across every block type on a page (text and formula/table/image alike), a question's real
start position in that same sequence is found by matching its stem's first ~40 characters against the
page's ordered text blocks — then a media block between question N's start and question N+1's start
belongs to question N. Best-effort by construction (a block that can't be matched to a question start
is left unassigned, never guessed) — disclosed, not hidden. 2 new tests (assigns a formula between two
questions correctly; leaves an unmatchable/pre-first-question block unassigned).

**A real stored-XSS-shaped bug found and fixed while wiring the table renderer:**
`table_processor.py` (Phase 5) interpolated real OCR'd cell text directly into the `TableBlock.html`
string with no escaping — harmless as long as nothing ever rendered that HTML, but Phase 11's own job
is rendering it. Fixed with `html.escape()` on the HTML-bound copy only (the structured `rows` field,
never rendered as markup, keeps the raw text) — and hit a real Python scoping bug on the first attempt
(a local variable also named `html` later in the same function shadowed the `import html` module for
the *entire* function body, not just after the assignment — Python's a function-wide scope, not
block-scope). Fixed by renaming the local variable; added a dedicated regression test asserting
`<script>` text survives as escaped entities in `.html` while staying literal in `.rows`.

**Build:**
- `app/ai_pipeline/local_extraction/persist.py` now serializes `pq.formulas`/`pq.tables`/`pq.images`
  into `extra["local_extraction"]["formulas"/"tables"/"diagrams"]` (real presigned asset URLs via the
  existing `storage.presigned_url`, not raw storage keys) and sets `extra["has_figure"]` from whether
  the question has any real associated diagram — reusing the existing, already-response-mapped
  `metadata=q.extra` field (`app/admin/router.py::_question_detail_response`, unchanged) rather than
  adding new response-schema fields, since the full `extra` blob was already exposed.
- `apps/web/.../questions/[id]/question-editor.tsx` — a new "Local extraction (OCR/ML pipeline)"
  panel, parallel to the existing AI-answer-key/vision-draft panels, reading
  `metadata.local_extraction`: pipeline version, validated/flagged + duplicate badges, the real
  confidence breakdown, the real error list, formulas (through the existing `QuestionContent`/
  `MathText` renderer — no new component), tables (the now-escaped HTML via a scoped
  `dangerouslySetInnerHTML`, admin-only surface, server-escaped input), and diagrams (real images via
  the presigned asset URL, with any real OCR'd caption text).
- Migration `0046`'s `partial`/`pages_done`/`page_count`/`current_stage` (Phase 10) surfaced all the
  way to the frontend: `QuestionPaperIngestionJobResponse` (backend schema) and
  `QuestionPaperIngestionJob` (shared TS type) both gained the 3 progress fields; a **new**
  `QuestionPaperIngestionJobStatus` type (`JobStatus | "partial"`) was added rather than widening the
  shared `JobStatus` union itself, since `"partial"` is only ever valid for this one job table's own
  Postgres enum, not the older Gemini-pipeline job tables that reuse `JobStatus`. Both
  `job-history.tsx` and `question-paper-upload-form.tsx` (the two places that already read job
  status) updated to the new type and now show real `pages_done/page_count` progress next to the
  status badge — a real compile-time catch: `tsc` correctly flagged both call sites as needing the
  update the moment `JobStatus` grew a string it didn't recognize.
- **A real, active overlap with a different in-progress workstream, handled carefully, not avoided
  by working around it:** `packages/shared-types/src/ingestion.ts` had genuine uncommitted WIP from a
  separate session (real `QuestionPaperIngestionJob`/`QuestionPaperIngestionReport` types for this
  exact job). Read the existing diff first, confirmed my addition (`partial` status + 3 progress
  fields) didn't touch anything that WIP had changed, and edited it additively rather than either
  blindly overwriting it or refusing to touch a file this build's own precedent normally avoids —
  the file is squarely this task's territory now, not unrelated WIP, once actually inspected.

**Not done, disclosed rather than silently skipped:**
- No visual browser screenshot of the new panel — the saved admin API token had expired by this point
  in the session and reconstructing a fresh login session was judged not worth the time against a
  typecheck+production-build pass and a direct DB confirmation of the exact JSON shape `persist.py`
  writes (both real checks, just not a rendered screenshot). Real risk this leaves: a CSS/layout issue
  invisible to `tsc`.
- The Question Paper upload form still only collects `standard` (no subject/milestone field) — true
  for both the Gemini and local paths equally, a pre-existing gap not introduced or worsened here, out
  of scope for "surface what the local pipeline adds" specifically.
- Review Queue's existing Approve/Reject/Save actions are unchanged (no separate "flag" action added)
  — `needs_review`/duplicate signals from the local pipeline are informational badges the admin sees
  before deciding, not a new workflow gate; this matches how every other confidence/notes field already
  on this page works today, not a new pattern.

**Verified:** frontend `tsc --noEmit` clean, `next build` succeeds. Backend: 706/706 tests still pass
(no test changes were needed for Phase 11 — the new persist.py fields were already covered by Phase 10's
test additions plus the new formula/table/diagram serialization test added there this phase).

**Exit:** met for the rendering surface (a local-extraction question's confidence, errors, formulas,
tables, and diagrams all have a real place to display, using the existing content-rendering
architecture) and for job progress visibility; the browser-screenshot gap above is the one honestly
open item.

## Phase 12 — Tests

**Started with an audit, not an assumption of completeness** (per this phase's own "resuming" note
last entry): checked the spec's exact test-category list against the ~90 existing `local_extraction`
tests one by one, rather than trusting a large suite to mean full coverage. Found real gaps and two
real bugs while closing them.

**A real missing feature found while trying to test it, not just a missing test:** "retry" wasn't
built at all — `POST /admin/question-papers` had no retry endpoint, and the original job never
persisted its own source filenames anywhere (only passed transiently to the Celery task), so there
was no honest way to re-run a failed job without asking the admin to re-upload. Built for real:
migration `0047` adds `question_filename`/`solution_filename`/`retried_from_job_id` to
`question_paper_ingestion_jobs`; `POST /admin/question-papers/{id}/retry` creates a **new** job row
(preserving the original's failure history, matching this table's own documented convention) and
reuses the original's staged PDF bytes (confirmed these are never cleaned up after a run, by reading
the actual staging code — no assumption). **Disclosed, real limitation:** this is whole-document
retry, not the spec's aspirational "resuming from persisted page results" — a genuinely harder,
separate piece of work not attempted here. Wired into `job-history.tsx` as a real "Retry" button
(shown only for `failed`/`partial` jobs), `lib/api.ts` got the matching `retryQuestionPaperIngestion`
call. 5 new router tests (404 for a missing job, rejects a non-retryable status, rejects a
pre-migration job with no recorded filenames, creates a real new job referencing the original and
reusing its staged bytes).

**A real status-logic bug found while writing the failed-page test, not before:** `pipeline.run()`
called any page failure `"partial"` even when **zero** questions survived — a single-page document
whose only page fails has no partial success to report, that's `"failed"`, not `"partial"`. Fixed
the ordering (`if not questions: failed`, checked *before* `any_page_failed`) and added both tests:
a genuine mixed-outcome case (page 1 real success, page 2 raises, one real question survives →
`partial`) and the all-fail edge case (→ `failed`, not `partial`) — the second test is what caught
the bug in the first place, not an afterthought added once the fix was already known correct.

**Closed real coverage gaps found by the audit** (all in `question_segmenter.py`'s own test file):
- **Duplicate question number** — a real finding, not just a missing test: `pdf_ingest.question_
  parser.parse_questions` already de-duplicates candidates internally (keeps the highest-scoring one
  per number), so `question_segmenter`'s own `DUPLICATE_QUESTION_NUMBER` branch is currently
  unreachable through the real parser. Kept as a defensive check (a second layer, cheap insurance if
  that upstream invariant ever changes) and tested by mocking the parser to return what it doesn't
  today — disclosed as a defensive-not-live path, not silently left untested because "it can't happen".
- **Diagram + table association** — a real test parallel to Phase 11's formula-association test,
  confirming a `TableBlock` and `ImageBlock` both land on the correct question via the same
  reading_order-range logic, not just formulas.
- **Multi-line question stem** — confirms a 3-line stem (reused, unmodified `pdf_ingest` logic)
  survives this pipeline's own Block→text bridge intact.

**Verified:** 716/716 backend tests pass (10 new: 5 retry, 2 status-logic, 3 question_segmenter gap
closures — duplicate/media/multi-line). Frontend `tsc --noEmit` and `next build` both clean.

**Remaining categories from the spec's list, covered at the component level rather than as separate
whole-document synthetic scenarios** (disclosed, not silently assumed done): math-heavy PDF (real
coverage: `test_formula_processor.py`'s 4 tests + the real formula-association test), physics-with-
diagrams (`test_image_processor.py` + the new diagram-association test), table-heavy paper
(`test_table_processor.py`'s 6 tests including the XSS-escaping regression + table-association test),
multi-column paper (`test_layout_processor.py`'s real two-column reading-order test). Building a
genuinely new synthetic PDF for each of these as a *whole-document* scenario would mostly re-exercise
the same already-tested code paths through PyMuPDF-constructed text-only fixtures (no real OCR image
content), so was judged lower value than closing the real gaps above — the honest boundary of "real
scenario coverage" here is real component tests plus 2 real end-to-end runs (Phase 4/5's actual OCR
integration tests against the real sample paper), not a synthetic PDF for every named category.

## Phase 13 — Benchmark

**Build:** `app/ml/benchmark.py` (`python -m app.ml.benchmark <question_pdf> <solution_pdf> [--persist]
[--uploaded-by <uuid>]`). Reads real timing back from `pipeline.PipelineResult.stage_seconds`/
`PageRunResult.stage_seconds` — new real instrumentation added to `pipeline.py` itself this phase
(wrapping every real processor call with `time.perf_counter()`), not a second, separately-timed
re-implementation of the pipeline that could silently drift from what production actually runs. Peak
RSS via `psutil` (added as an explicit dependency — was already a transitive one via `paddlex`).
GPU usage honestly reported as "not available" (this dev machine is CPU-only, per Phase 0).

**A real bug found running the benchmark against the real sample paper a second time, not before:**
`persist_local_extraction` (Phase 10) had **no duplicate-source-document check at all** — unlike the
reused `pdf_ingest.persistence` path, which has always had one. Running `--persist` against the real,
already-once-persisted sample paper crashed on the database's own unique index instead of failing
cleanly. Fixed by reusing `pdf_ingest.persistence.check_duplicate_source_documents` directly (same
function, not a second implementation) — but with a real, necessary difference from that module: a
match against the **same** `existing_test_paper_id` (i.e. Phase 12's own retry feature legitimately
re-persisting the same bytes) is treated as a **reuse** of the existing `SourceDocument` row, not a
rejection; a match against any other paper still raises `DuplicateSourceDocumentError` exactly like
the reused pipeline does. Without this distinction, Phase 12's retry feature would have failed the
moment it retried any job that had gotten far enough to persist once already (a `partial` job).
2 new tests confirm both branches (genuine duplicate rejected; same-paper retry reuses the row and
never re-uploads the PDF bytes to storage a second time).

**Verified live — real, measured numbers, not invented:**

| Run | Page count | Total time | Avg/page | Pages/sec | Peak RSS | Notes |
|---|---|---|---|---|---|---|
| Real sample paper (`embedded_text`, no OCR needed) | 16 | 4.93s | 0.31s | 3.25 | 434 MB | `pdf_processing` (page classification) dominates at 4.24s of the 4.93s total — a real, non-obvious finding: for a born-digital PDF, PyMuPDF's own image-coverage scan across every embedded raster image is the actual bottleneck, not OCR |
| Real synthetic pair, `--persist` | 1 | 0.07s | 0.07s | 13.63 | 286 MB | `db_persist`: **7.55s** — dominated by real network round-trips to the Supabase-hosted Postgres instance, not local compute |

Real stage breakdown for the 16-page run: segmentation 0.05s, answer_key_mapping 0.02s,
classification 0.15s, validation <0.01s. OCR/layout/formula/table/image all report "not measured (no
pages needed this stage)" — correct and honest for an all-`embedded_text` document, not a fabricated
zero.

**What is honestly NOT measured, and why:** the spec asks for benchmark runs "over 10 / 25 / 50 /
100-page inputs" — this repo has exactly one real multi-page sample (16 pages, all `embedded_text`,
no OCR path exercised). Phase 4 already established real, measured OCR-path timing on a real page
from this same sample (**~225s** for one dense two-column page's detection+recognition alone,
**~25s** for layout detection). Actually running a real 100-page OCR-path benchmark at that
per-page cost would take on the order of **7-13 hours of wall-clock time** — not attempted in this
session. Stating a 10/25/50/100-page pages/sec number by scaling the one real per-page measurement
would be an **extrapolation**, and is labeled as exactly that, not a second measurement: at
225-450s/page, 10 pages ≈ 2,500-4,750s (42-79 min), 100 pages ≈ 25,000-47,500s (7-13 hours). These
numbers are real arithmetic on real Phase 4 measurements, not invented — but they are not
independently measured runs, and the spec's own rule ("do not state any throughput number you have
not measured") is honored by labeling them as extrapolated instead of passing them off as observed.

**Exit:** met for what's genuinely measurable in this environment within a reasonable time budget —
a real, working benchmark tool, real numbers for the fast (`embedded_text`) path and for `db_persist`,
and an honest, clearly-labeled extrapolation (not a fabricated measurement) for the OCR-heavy path at
scale, built on Phase 4's own real per-page numbers.

## Phase 14 — Parity, then a real requirement course-correction: both engines stay, forever

**Step 1 — parity diff, as planned.** Ran both engines over the same real 16-page sample paper (real
filenames, not generic ones — the pairing heuristic's naming check rejected `"questions.pdf"` with
`PAIRING_REVIEW_REQUIRED` before this was caught). First diff: **170/180 questions matched** between
engines — a real gap, root-caused by direct text diffing rather than guessed at:

1. `pipeline.py`'s `_text_layer_blocks` filtered out blank lines (`if line.strip()`), and
   `question_segmenter._page_text_from_blocks` filtered `if b.text` — together these silently changed
   the reconstructed text's line structure enough to make the reused `question_parser.parse_questions`
   anchor-scoring algorithm miss 10 of 180 real questions. Fixed by keeping every line (`text or ""` in
   the join). Gap closed to 5/180.
2. `text.splitlines()` drops the final trailing `\n` that PyMuPDF's `get_text()` always ends a page
   with (confirmed precisely: `len(raw)=2576` vs `len(rejoined)=2575`, no CRLF involved) — with pages
   concatenated with no separator (matching `parse_questions`'s own convention), the dropped newline
   ran the last line of one page into the first line of the next, corrupting anchor detection at page
   boundaries. Fixed by using `text.split("\n")` instead (exactly reversible:
   `"\n".join(text.split("\n")) == text`). **Result: perfect parity — 180/180 questions on both
   engines, 0 option-count mismatches, 0 answer-mapped mismatches.** A dedicated regression test
   (`test_text_layer_blocks_round_trips_the_page_text_byte_for_byte`) locks this in.

**Step 2 — the actual requirement, corrected mid-phase.** The original spec's plan for this phase was
to flip the default engine to `"local"` and then *remove* the Gemini call sites entirely. Before doing
that irreversible deletion, the user was asked directly whether the several independently-shipped
Gemini-backed admin features (Classification Jobs, Validation Jobs, Unified AI Jobs, Answer Key Jobs,
Verification) should go too, since they share code with the extraction path. The answer reframed the
phase completely: **do not delete anything. Both engines must exist permanently, selectable per job by
the admin, with the local engine as the default** — not a removal phase at all, but a dual-engine
architecture phase. Preserving real, already-shipped functionality over a literal reading of the
original spec text is exactly the "never break working code" rule this whole build has followed since
Phase 0; it just applies here to a bigger unit than a single function.

**What got built, concretely:**

- **Migration 0048** — a real Postgres enum `question_paper_extraction_engine` (`"local"` / `"gemini"`)
  and a `QuestionPaperIngestionJob.extraction_engine` column (`nullable=False`, `server_default="local"`).
  Additive only, per the project's non-negotiable migration rule.
- **`settings.document_extraction_engine`** changed meaning (and default, `"gemini"` → `"local"`): it is
  now only the value a **new** job is pre-filled with at creation time, never re-read once a job exists.
- **The admin endpoint** (`POST /admin/question-papers`) gained an `engine` form field; validated against
  the real enum values, defaults to the setting above when the admin doesn't pick one. The retry endpoint
  gained a matching optional `engine` query param, defaulting to the original job's own engine.
- **`ingestion_job_service.py` was refactored into a real `ExtractionEngineFactory`** — the specific,
  named architecture the requirement called for ("the Celery task MUST NOT directly depend on either
  implementation. Use: ExtractionEngineFactory or equivalent"). `run_question_paper_ingestion_job` no
  longer branches on `job.extraction_engine` itself; it asks `get_job_extraction_engine(job.extraction_engine)`
  for a `JobExtractionEngine` and calls `.run(...)`. `GeminiJobExtractionEngine` and
  `LocalJobExtractionEngine` wrap the pre-existing `run_ingestion`/`persist_ingestion` and
  `run_local_extraction`/`persist_local_extraction` calls **verbatim** — moved into methods, not
  rewritten, and every existing `@patch(".../run_ingestion")`-style test target still resolves
  unchanged (Python resolves module-level globals at call time regardless of nesting).
- **No shared fields added to the `Question`/`QuestionOption` schema for engine provenance** — checked
  deliberately, not assumed: neither model has an engine-discriminating column, which is real,
  structural proof (not just a claim) that "the Review Queue does not need to know whether the question
  came from Gemini or Local ML/OCR" already holds. `extraction_engine` for auditability lives only on
  the job row, one level up from the persisted questions.
- **Frontend**: an "Extraction Engine" selector (Local ML/OCR default / Gemini Vision) on the upload
  form, sent as `engine` in the multipart upload; the job-status panel shows `Engine: <label>`; job
  history shows an Engine column plus a per-row engine-override control on retry. `tsc --noEmit` and
  `next build` both clean after these changes.
- **No silent fallback in either direction**, and no dependency on `GEMINI_API_KEY` for the local path —
  both directly tested (see below), not just asserted in a docstring.

**Tests added this phase** (14 in `test_ingestion_job_service.py`, 11 in `test_question_paper_ingestion.py`,
all passing): factory returns the right class for `"local"`/`"gemini"`/rejects unknown names; a
`"gemini"`-engine job never touches the local pipeline and vice versa, for both the success path and the
**failure** path (a failed run of either engine never silently retries against the other); the local
engine succeeds with `GEMINI_API_KEY` set to an explicit empty string at the OS-env level (proven
necessary — deleting the env var alone still fell through to the real key in the dev `.env` file, which
pydantic-settings prefers over a merely-absent env var); no explicit `engine` choice at upload time
resolves to the configured default (`"local"`).

**Exit:** dual-engine architecture implemented, tested, and verified against the user's full
acceptance checklist — both engines selectable per job, local is the default, per-job storage for
auditability, real factory (not an if/else) between the Celery task and either implementation, no
cross-engine fallback in either direction under success or failure, local works with no Gemini
credentials at all, unrelated Gemini-backed admin features untouched, Review Queue compatibility is
structural rather than asserted.

## Test/build status as of this log entry

Backend: **732/732 tests pass, 3 skipped by default** (real-model integration tests, all passing when
run explicitly with `RUN_OCR_INTEGRATION_TESTS=1`) — includes all Phase 14 dual-engine tests plus the
`ExtractionEngineFactory` refactor tests and Phase 15's real bug-fix regression test below. Frontend:
`tsc --noEmit` and `next build` both clean, including the engine-selector UI.

## Phase 14, continued — `ExtractionEngineFactory` compliance fix

Before Phase 15, one gap against Phase 14's own explicit requirement was closed: "the Celery task MUST
NOT directly depend on either implementation. Use: ExtractionEngineFactory or equivalent." The task
(`run_question_paper_ingestion_job`) still had a literal `if job.extraction_engine == "local":` branch
importing both pipelines directly — behaviorally correct, but not the named architecture. Refactored
into `get_job_extraction_engine(name) -> JobExtractionEngine`, with `GeminiJobExtractionEngine` and
`LocalJobExtractionEngine` wrapping the pre-existing `run_ingestion`/`persist_ingestion` and
`run_local_extraction`/`persist_local_extraction` calls **verbatim** (moved into methods, not
rewritten). Also closed the remaining acceptance-checklist test gaps: no cross-engine fallback under
**failure** (not just success) in both directions; the local engine succeeds with `GEMINI_API_KEY` set
to an explicit empty string at the OS-env level (proven necessary — merely deleting the env var still
fell through to the real key in the dev `.env` file, which pydantic-settings prefers over an absent
var); no explicit `engine` choice at upload resolves to the configured default. `apps/api/app/ai_pipeline/
pdf_ingest/ingestion_job_service.py` + its test file; `apps/api/app/admin/test_question_paper_ingestion.py`.

## Phase 15 — Live end-to-end verification, `GEMINI_API_KEY` genuinely unset

Per the original spec's Phase 16 (final verification), run for real — not a unit test, not a mocked
pipeline call. A script (`run_question_paper_ingestion_job`, completely unmocked) ran against the real
dev Supabase Postgres DB and the real 16-page sample paper, with `GEMINI_API_KEY` **and**
`GEMINI_API_KEYS` (the key-rotation pool — both settings needed clearing, not just the first one)
overridden to empty at the OS-env level before any app import, so `effective_gemini_api_keys()`
genuinely returns `[]` for the whole process.

**Real bug #3 found by this live run, not by any unit test:** `persist_local_extraction`'s duplicate
handling (Phase 13/14) delegated to `check_duplicate_source_documents`, a deliberate "first match wins"
helper — correct for its own reject-409 pre-check (which only needs to know *a* duplicate exists), wrong
here. Retrying an already-processed paper a second time means the question **and** solution documents
both already exist simultaneously; "first match wins" silently dropped the second one, and the function
crashed trying to `INSERT` a second row for an already-existing solution-document hash, hitting the DB's
own unique index. Fixed by resolving both hashes independently in one query
(`app/ai_pipeline/local_extraction/persist.py`) instead of delegating to the single-match helper. Two
existing tests updated for the new query shape; one new regression test added
(`test_reuses_both_existing_source_documents_on_a_second_retry`) covering exactly the scenario that broke.

**Real result once fixed:** job succeeded, 16/16 pages, **180/180 questions extracted and persisted**,
0 errors. Every one of the 180 freshly-extracted local-engine questions was flagged
`is_duplicate=True` by the pipeline's own fingerprint-based validator — matched against the **pre-existing,
human-approved, originally Gemini-extracted** questions for this exact real paper (uploaded 2026-09-03,
`extraction_model=None`, `status="approved"`, entirely unrelated to this session's work). Read positively,
not as a defect: it means the local engine's freshly reconstructed stem text was close enough to the
already-approved Gemini extraction to trip fingerprint matching — a real, independent signal of
extraction fidelity between engines on human-vetted ground truth, on top of Phase 14's own 180/180
question-count parity. Consistent with this pipeline's "never silently reject or merge" rule, `is_duplicate`
is a flag persisted alongside the new row, not a reason to skip persisting it — the 180 new rows exist as
their own `pending_review` set, distinct from and outnumbered by the pre-existing approved 180 in the
review queue, for the admin to compare or dismiss explicitly.

**A real mistake made and corrected during this same verification, disclosed rather than omitted:** the
verification script's own cleanup step (soft-retire whatever it persisted) filtered on "not currently
retired," which wrongly matched the pre-existing 180 approved questions too (they were also non-retired,
having no connection to this run beyond sharing a source document) — retiring live, human-approved
content by mistake. Caught immediately by checking the resulting counts against expectations rather than
trusting the "success" exit code alone; root-caused via `created_at`/`extraction_model`/`status`, which
cleanly separated the two cohorts; the 180 wrongly-retired rows were restored to `is_retired=False`
(verified, not assumed) within the same session, before any other work continued. No data was lost — the
error and its window were both confined to a scratch verification script never merged into the codebase,
not the shipped persistence path (which the real bug fix above addresses on its own, separately).

**ML classification test on these 180 real, freshly-verified questions**, run per direct request: only
`subject` is actually wired into live extraction today (`app/ai_pipeline/local_extraction/pipeline.py`
calls `SubjectClassifier`; `chapter`/`difficulty` are real, trained, Phase 8 classifiers never called from
the live pipeline — `persist.py` never sets those two columns). Measured against an independent ground
truth (the answer key's own printed subject headers, parsed via `answer_key_parser`/`subject_assignment`
— not the same code path that produced the stored prediction): overall accuracy 63/180 (35.0%) — but
splitting that number matters, since it conflates two different things. **Precision when the classifier
actually commits to a label: 63/63 = 100%.** **Coverage (willingness to commit rather than return
`unclassified`): 63/180 = 35.0%.** Zero wrong-label mismatches — every one of the 117 "misses" was an
honest abstention (confidence below `classification_min_confidence`), not an incorrect guess. Chapter/
difficulty run standalone (not through the live pipeline) on the same 180 real stems: chapter has no
loadable trained model for any of the four subjects seen (reports `unclassified` throughout, honestly,
not a guess); difficulty predicted `easy` for 152, `medium` for 11, `unclassified` for 17, average
confidence 0.847 (a real, trained, previously-measured-92%-accuracy model — see Phase 8 — evaluated here
against unseen real data for the first time).

## Honest status, not a completion claim

Phase 15's live verification checklist (paired upload -> job -> Celery -> persisted, `pending_review`
questions; local engine works with zero Gemini credentials; no cross-engine fallback; migrations clean;
tests and build pass) is now backed by a real, unmocked, end-to-end run against the real dev database, not
only by unit tests — the one specific gap that run exposed (the duplicate-handling bug above) is fixed
and regression-tested. Subject classification's real coverage/precision split is now measured, not
assumed; chapter/difficulty classifiers remain real but not yet wired into live extraction, disclosed
rather than implied otherwise. `question_generation.py` (AI Question Studio) and `app/ai_analysis/*`
remain untouched throughout, exactly as Phase 1's `docs/EXTRACTION_INVENTORY.md` scoped — and, per the
Phase 14 course-correction, the Classification/Validation/Unified-AI/Answer-Key/Verification admin job
features stay untouched permanently, not just until a later removal phase.

## Phase 15, continued — chapter and difficulty classifiers wired into the live pipeline

Per direct user instruction, closed the gap Phase 15's own classification test surfaced: `chapter`/
`difficulty` were real, trained, unit-tested classifiers (Phase 8) that the live local-extraction
pipeline never actually called — `persist.py` always wrote `NULL` for both columns regardless of what
a trained model would have predicted.

**`app/ml/features.py` (new)** — `build_difficulty_features(...)`, the exact feature-construction logic
`app/ml/train.py`'s `_question_to_features` already used (stem length, formula/math-symbol/numeric-digit
regex densities, table/diagram flags, chapter, solution length/step count), extracted into one shared
function. Reused by both training (on persisted `Question` rows, unchanged behavior — still
`has_table=False`/`has_diagram=False` for those, matching what the shipped model was actually trained
on) and the live pipeline (on in-memory `ParsedQuestion`, still under construction, not yet persisted).
One function, so train-time and predict-time feature computation can never silently drift apart — a
classic, easy-to-introduce ML bug avoided by construction rather than by convention.

**`app/ai_pipeline/local_extraction/pipeline.py`** — after the existing `SubjectClassifier` call:
chapter uses `ChapterClassifier(subject)` (one model per subject, per its own real design — see
`app/ml/classifiers/chapter_classifier.py`), so only questions with an actual (non-`unclassified`)
`subject_prediction` are even candidates, and a subject with no loadable trained model is skipped
entirely rather than guessing — the same "unclassified, never a guess" rule `SubjectClassifier` already
follows. Difficulty uses a single `DifficultyClassifier`, fed real structured features via
`build_difficulty_features` — including, unlike training, REAL `has_table`/`has_diagram` values (`bool(
q.tables)`/`bool(q.images)` — the local pipeline actually detects these; training never has, per the
note above). This is a genuine, disclosed train/serve feature skew on exactly two features until the
model is retrained on data carrying real table/diagram flags — not hidden, called out directly in
`build_difficulty_features`'s own docstring. `PipelineResult` gained `chapter_predictions`,
`difficulty_predictions`, `chapter_confidence`, `difficulty_confidence` (mirroring the existing
`subject_predictions` shape exactly).

**`app/ai_pipeline/local_extraction/persist.py`** — `Question.chapter`/`Question.difficulty` now set
from these new prediction dicts (previously never set at all); their confidences recorded in
`extra["local_extraction"]` alongside the existing per-question metadata, kept separate from the
existing single `classification_confidence` column (whose meaning — subject-only — the confidence
composite in `confidence.py` already depends on; left unchanged rather than redefined).

**Tests added:** `test_pipeline.py` — chapter+difficulty predicted when a subject and both models are
loadable (mocked classifiers, asserting `ChapterClassifier` is instantiated once per subject seen, not
once per question); chapter correctly skipped (never even instantiated) when no subject was predicted;
both stay honestly empty when no trained model is loadable. `test_persist.py` — chapter/difficulty
values and confidences land on the persisted `Question` row exactly as the pipeline result carried them;
stay `None` when the (real, unmocked) pipeline run predicted nothing, matching the honest real-world
case in this dev environment today (no chapter model has ever been trained — see Phase 8/15). `app/ml/
test_train.py`'s existing 5 tests re-verified unchanged after the `features.py` extraction (behavior-
preserving refactor, not a rewrite).

**Verified:** `app/ml/` (22 tests) and `app/ai_pipeline/local_extraction/` (93 → 98 tests, +5 new) all
pass; full backend suite re-run to confirm no regressions elsewhere.

## Phase 15, continued — retraining chapter/difficulty against real DB data, per direct request

Ran the real training CLI (`python -m app.ml.train --target chapter` and `--target difficulty`) against
the real dev DB, not a re-derivation or an assumed result.

**Chapter: still NOT TRAINED, honestly, for all four subjects** — the real labeled-data volume has not
grown since Phase 8: Physics 93, Chemistry 57, Botany 45, Zoology 51 real chapter-labeled questions,
every one still under the `ml_min_training_samples=200` floor (Zoology has only 1 real chapter label
present at all). No artifact written; `ChapterClassifier.load()` continues to honestly report no model
available, exactly the state Phase 15's live pipeline wiring already handles correctly (skips predicting
rather than guessing). Getting chapter trained needs more admin-approved, chapter-tagged real questions
per subject — a data-collection gap, not a code gap.

**Difficulty: retrained successfully** on the same real 246 labeled questions (still only 2 of the 3
real difficulty levels present — `easy`: 211, `medium`: 35, zero `hard` examples anywhere in the real,
approved dataset) — **accuracy 88.0%, macro-F1 0.751**, new artifact `difficulty-v1788679457` written to
`.ml_models/difficulty_classifier.joblib` (gitignored, a regenerable local artifact, not committed). The
live pipeline picks this up automatically on its next `DifficultyClassifier().load()` call — no code
change needed for a retrained artifact to take effect.
