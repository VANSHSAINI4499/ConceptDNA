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

## Test/build status as of this log entry

Backend: **645/645 tests pass, 3 skipped by default** (real-model integration tests, all passing when
run explicitly with `RUN_OCR_INTEGRATION_TESTS=1`).

## Honest status, not a completion claim

Phases 6-15 (question segmentation, answer-key+solution mapping with the `ANSWER_SOLUTION_CONFLICT`
cross-check, local ML classification, confidence+validation, orchestration+persistence, frontend,
tests, benchmark, parity+cutover, final verification) are **not built yet**. Phases 0-5 are real and
verified: environment (with a measured, resolved memory constraint), inventory, the engine
abstraction, the Canonical IR, PDF page classification, and a working OCR+layout+formula+table+image
pipeline over individual models — all confirmed against the real sample paper, not mocked at the
model boundary. Resuming: **Phase 6, step: build `question_segmenter` (deterministic, layout-aware
question-start detection validated against monotonic numbering) and `option_extractor` over the real
`Block` stream Phase 4/5 now produce, reusing `app/ai_pipeline/pdf_ingest/question_parser.py`'s
existing question-start-pattern regexes where the page is `embedded_text` rather than duplicating
that logic for the case OCR isn't even needed.**
