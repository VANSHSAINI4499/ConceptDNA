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

## Test/build status as of this log entry

Backend: **610/610 tests pass** (597 before this work + 13 new: 7 engine, 6 IR).

## Honest status, not a completion claim

Phases 3-15 (PDF ingestion-layer page classification, OCR+layout→Blocks, tables/formulas/diagrams,
question segmentation, answer-key+solution mapping, local ML classification, confidence+validation,
orchestration+persistence, frontend, tests, benchmark, parity+cutover, final verification) are **not
built yet**. This is a genuinely large, multi-phase build (the spec itself scopes 15 phases with real
ML training and a full OCR/layout/formula stack). Phase 0's memory finding above is now resolved into
a concrete design decision (individual models, loaded and released one at a time, never the
monolithic `PPStructureV3` pipeline object) — that decision is what Phase 3/4 should build against.
Resuming: **Phase 3, step: build `pdf_processor` (per-page `embedded_text`/`scanned`/`mixed`
classification, reusing `app/ai_pipeline/renderer.py`'s existing `render_page`/`extract_text_layer`
rather than duplicating them), then Phase 4's OCR+layout stage using the individual
`LayoutDetection`/`TextDetection`/`TextRecognition` model classes confirmed working above — not
`PaddleOCR`/`PPStructureV3` as single objects.**
