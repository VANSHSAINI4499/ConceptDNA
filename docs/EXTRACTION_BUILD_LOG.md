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

**Exit:** partially met. Text detection/recognition (PP-OCRv6) verified working with real output.
`PPStructureV3` verified *initializing and executing* (real model downloads, real inference started,
no crash) but not verified *complete* within this session — left running in the background; will be
confirmed in a follow-up entry once it finishes, per this phase's own exit bar ("no theory, prove it
ran"). Not claiming this phase fully done until that number exists.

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
ML training and a full OCR/layout/formula stack) — Phase 0's CPU-inference-speed finding above is a
real, material input to how the remaining phases should even be paced (e.g. `EXTRACTION_MAX_WORKERS`,
whether `PPStructureV3`'s full pipeline is used per-page or only its cheaper sub-pipelines are used
selectively). Resuming: **Phase 0, step: confirm `PPStructureV3`'s single-page run actually completes
and record its real wall-clock time, then decide (with that number in hand) whether the full pipeline
or a lighter subset is what Phase 4 onward should build against.**
