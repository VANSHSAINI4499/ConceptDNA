# Extraction Inventory (LOCAL_EXTRACTION_PIPELINE.md Phase 1)

Every Gemini/vision call site found via `rg -ni "gemini|generativeai|vision|google.*ai" apps/api apps/web`,
classified and marked for replacement.

| Call site (file:line) | What it does | Category | Replace? |
|---|---|---|---|
| `app/ai_pipeline/extractor.py:184` `extract_page()` | Vision extraction of one question-paper page (stem/options/formulas) | EXTRACTION | **Yes** — core target of this build |
| `app/ai_pipeline/extractor.py:223` `extract_solution_page()` | Vision-recovery fallback: reads worked solutions from a page image when the PDF text layer is corrupted (uncommitted WIP as of this phase) | EXTRACTION | **Yes** |
| `app/ai_pipeline/answer_key.py:56` `generate_answer_key()` | Vision extraction of the answer-key block from a page image | EXTRACTION | **Yes** |
| `app/ai_pipeline/classifier.py:71,114` `classify_question()`/`classify_questions_batch()` | Subject/chapter/difficulty classification of an already-extracted question via vision+Gemini | EXTRACTION | **Yes** — replaced by local ML (subject/chapter/difficulty classifiers, Phase 8) |
| `app/ai_pipeline/validator.py:58` `validate_question()` | Second-look validation of an already-extracted question | EXTRACTION | **Yes** — replaced by deterministic `validator.py`/confidence scoring (Phase 9) |
| `app/ai_pipeline/unified.py:53` `generate_unified_result()` | Combines extract+classify+validate into one Gemini call (cost optimization) | EXTRACTION | **Yes** — no longer needed once local has no per-call API cost |
| `app/ai_pipeline/unified_service.py` | Orchestrates `unified.py` over a batch of questions (`UnifiedAIJob`) | EXTRACTION (orchestration) | **Yes** — superseded by the new pipeline's own orchestration (Phase 10) |
| `app/ai_pipeline/solver.py:70` `solve_question()` | Independently re-solves an already-extracted question from scratch, for QA | EXTRACTION (QA/audit, not on the critical path to `pending_review`) | **No, not required for MVP** — a separate, manually-triggered `VerificationJob`, gated by `auto_chain_verification` (default off). Stays Gemini-only; doesn't block "GEMINI_API_KEY unset" for core extraction. |
| `app/ai_pipeline/verifier.py:72` `verify_solution()` | Cross-checks the solver's independent answer against the extracted one | EXTRACTION (QA/audit, same as above) | **No, not required for MVP** — same reasoning as `solver.py` |
| `app/ai_pipeline/question_generation.py:?` `generate_question_draft()` | Admin-authored prompt → Gemini drafts a brand-new practice question (AI Question Studio) | **GENERATIVE** | **No — out of scope, do not touch** |
| `app/ai_analysis/*` | Student performance analysis narrative (Phase 10 admin build) | **GENERATIVE** | **No — out of scope, do not touch** |
| `app/ai_pipeline/gemini_router.py` | Shared low-level Gemini client: model fallback chain, API-key rotation, usage tracking. Called by every row above **and** by the generative features. | INFRASTRUCTURE | **No — cannot delete.** Stays as the Gemini client for `question_generation.py`/`ai_analysis` even after extraction is fully local. Only the *extraction* call sites stop calling it (Phase 14). |
| `app/ai_pipeline/gemini_pricing.py`, `quota_guard.py`, `usage_models.py` | Supporting infra for the router above (pricing table, quota checks, usage-event schema) | INFRASTRUCTURE | **No** |
| `app/core/config.py` (`gemini_api_key`, `gemini_api_keys`, model-chain settings) | Settings surface for the router | INFRASTRUCTURE | **No** — stays for the generative features |
| `app/core/storage.py`, `app/core/db.py`, `app/core/parallel.py` | Generic helpers `rg` matched on unrelated words (e.g. "provider", docstring mentions) | OTHER | No — false-positive matches, not Gemini-specific |
| `app/system_health/service.py`, `app/platform_settings/*` | Admin-panel build (Phase 12): reports whether `gemini_api_key` is configured, and an AI-pipeline health check reading `AiUsageEvent` | OTHER | No — operational visibility, not a call site |
| `app/admin/test_ai_question_studio.py`, `app/ai_analysis/test_*`, `app/ai_pipeline/test_gemini_router.py`, `test_quota_guard.py`, `test_verification_service.py` | Tests for the rows above | OTHER | No — untouched except where their subject module is replaced |

## Already-existing, non-Gemini extraction path (found during this inventory, important context)

`app/ai_pipeline/pdf_ingest/` is a **separate, already-committed, deterministic text-layer parser**
(PyMuPDF text extraction → regex-based question/answer-key/solution parsing, joined by
`question_number`, `PipelineError` for structural failures, `needs_review` for per-item ambiguity —
already following most of this spec's own philosophy). It does **not** use OCR or an ML model; it
reads the PDF's embedded text layer directly, so it only works when the PDF has one. The
uncommitted `extractor.py` vision-recovery hook (`extract_solution_page`, `needs_vision_fallback`)
exists specifically for when that text layer is symbol-font/PUA-corrupted.

**This changes where the new local OCR/ML pipeline actually needs to slot in**: not as a full
replacement of a working system, but as the path for the cases the text-layer parser structurally
cannot handle — a scanned/image-only PDF (no usable embedded text at all), and structured
formula/table/diagram extraction (a regex parser over raw text can never produce LaTeX, table HTML,
or an image asset). `pdf_processor` (Phase 3) must classify each page `embedded_text` /
`scanned` / `mixed` and only invoke the local OCR/layout/formula pipeline where the existing
text-layer parser's output is insufficient — reusing `pdf_ingest`'s question/answer-key/solution
segmentation and `question_number` mapping logic where the extracted text is already good, rather
than duplicating it.

**Exit:** every Gemini/vision call site is classified above. Only the EXTRACTION rows (not QA/audit,
not generative, not infrastructure) are replaced by this build.
