# AI Provider Integration — Technical Architecture Review

**Scope:** the AI provider layer of ConceptDNA's ingestion pipeline (extraction → classification → answer-key generation → validation).
**Prepared:** 2026-08-04
**Basis:** direct reading of the current codebase (`apps/api/app/ai_pipeline/`, `apps/api/app/core/`, `apps/api/workers/`, `apps/api/app/questions/`, `infra/migrations/`). No code was modified to produce this document.

**Upfront finding, stated before anything else because it changes how to read every later section:** this document was originally commissioned as a comparative review of Gemini **and DeepSeek**. A full-codebase search (`apps/`, all markdown docs) turned up **zero references to DeepSeek anywhere** — no SDK, no client, no configuration key, no model name, no code path. The only AI provider integrated in this codebase, in any form, is **Google Gemini**. Sections 6, 7, and 12 are written honestly against that fact: they state what exists (nothing) rather than inventing plausible-sounding DeepSeek implementation details. An engineer reading this document should come away knowing DeepSeek is not implemented, not with a false impression that it is.

---

## 1. High-Level Architecture

```
Upload
  ↓
Extraction        (Gemini, vision)
  ↓
Classification    (Gemini, text)
  ↓
Answer Key Gen.   (Gemini, vision)
  ↓
Validation        (Gemini, vision)
  ↓
Review            (human, Admin UI — no AI call)
```

Each arrow is a **separately triggerable Celery job**, not a single monolithic chain. A configurable orchestration layer (`auto_chain_classification` / `auto_chain_answer_key` / `auto_chain_validation`, three independent booleans in `Settings`) controls whether finishing one stage automatically dispatches the next; all three default to `false`, and each stage remains independently callable regardless. "Review" is a human action in the Admin UI (`app/admin/router.py`'s approve/reject endpoints) — it makes zero AI calls itself; it's the terminal step that reads the AI stages' output.

| Stage | Provider | Model(s) | Vision or Text | Why this provider/model |
|---|---|---|---|---|
| Extraction | Gemini | `gemini_extraction_models` chain (11 models, cost-first order) | **Vision** — full rendered page image | `Architecture.md`'s documented long-term choice is OpenAI; Gemini is an explicit, temporary substitute because OpenAI credentials were never provided (see `Memory.md`, 2026-07-31 entry). Vision is mandatory, not a preference: the project's own empirical audit found the PDF's text layer unusable (collapsed word spacing, severed question numbers, silently dropped `√` symbols) — vision-first reading of the rendered page is the only path that produced correct output. |
| Classification | Gemini | `gemini_reasoning_models` chain (11 models, quality-first order) | **Text only** — no image sent | Same interim-substitution rationale. Text-only because classifying subject/chapter/topic doesn't need the image once the question text is already extracted; sending it would only add image-token cost for no accuracy gain (confirmed in the cost report also included in this project's history). |
| Answer Key Generation | Gemini | `gemini_reasoning_models` chain (shared with Classification/Validation) | **Vision** — the question's stored crop | Solving (not just describing) a question — especially `match_following`, `image_dependent`, and graph-based questions — genuinely requires reading the diagram, not just the extracted text, per the stage's own system prompt (`ANSWER_KEY_SYSTEM_PROMPT` in `app/ai_pipeline/prompts.py`). |
| Validation | Gemini | `gemini_reasoning_models` chain (shared) | **Vision** — the question's stored crop | Validation explicitly re-checks the extracted text and classification *against the image* ("does the extracted text match the image," "does the crop contain the correct figure") — this is only meaningful with vision. |

**A structural detail worth surfacing explicitly:** Classification, Answer Key, and Validation all share the exact same model list (`gemini_reasoning_models`). There is no separate "answer key model chain" or "validation model chain" in configuration — they are the same setting, reused by three different call sites.

---

## 2. AI Provider Abstraction

**This is the section where an accurate review has to correct the premise of the request.** There is no class hierarchy, no formal interface, no provider factory, and no dependency-injection container anywhere in this codebase. What exists is a much smaller, more pragmatic design: **one shared function plus one small stateful class**, both concerned entirely with *Gemini-internal* routing (which Gemini model, which Gemini API key) — not with routing between *different providers*.

### What actually exists

```
app/ai_pipeline/gemini_router.py
├── GeminiKeyPool          (class — the only stateful object in the "abstraction")
│     ._keys: list[str]
│     ._index: int             (thread-safe, forward-only pointer)
│     ._lock: threading.Lock
│     .current_key() / .current_index() / .advance(from_index)
│
├── get_default_key_pool() (module-level singleton, lazily built from Settings)
│
└── generate_with_fallback(models, contents, config, *, key_pool=None, stage=None, upload_id=None)
      — the single function every AI stage calls.
      — walks `models` (a caller-supplied ordered list) against the current key.
      — on 429 RESOURCE_EXHAUSTED: falls back to the next model in the list.
      — once every model in the list is exhausted for the current key: advances
        GeminiKeyPool to the next key and restarts the model walk.
      — any non-quota error (network, 5xx, malformed response) raises immediately.
      — returns (response, model_used) — a raw google-genai SDK response object,
        not a normalized cross-provider type.
```

There is no `AIProvider` base class. There is no `ProviderRouter` that selects between "Gemini" and some other named provider — the "router" in `gemini_router.py`'s name refers to routing **within** Gemini (model choice, key choice), not routing **between** providers. There is no `ProviderFactory`. There is no dependency-injection framework or container; `key_pool` is an optional constructor-style parameter with a lazy-singleton default, which is the closest thing to DI present, and it exists to make the function testable (the 13 unit tests in `app/ai_pipeline/tests/test_gemini_router.py` all pass an explicit `GeminiKeyPool` instance rather than touching the real singleton) — not to support swapping in a different provider's client.

### How the four stages plug into it

Each of the four stage modules (`extractor.py`, `classifier.py`, `validator.py`, `answer_key.py`) is a thin, stage-specific function that:

1. Builds a Gemini-shaped `contents` list (`google.genai.types.Part.from_bytes(...)` for images, plain strings for text).
2. Builds a Gemini-shaped `config` object (`google.genai.types.GenerateContentConfig`, carrying the `response_schema` — a Pydantic model — and `system_instruction`).
3. Calls `generate_with_fallback(models, contents, config, stage="...", upload_id=...)`.
4. Reads `response.parsed` (a Gemini SDK-specific attribute) and raises `RuntimeError` if it's `None`.

```python
# app/ai_pipeline/classifier.py — representative of all four stage modules
def classify_question(stem_text, options, declared_topics=None, *, upload_id=None):
    contents = [classification_user_prompt(stem_text, options, declared_topics)]
    config = types.GenerateContentConfig(
        system_instruction=CLASSIFICATION_SYSTEM_PROMPT,
        response_mime_type="application/json",
        response_schema=QuestionClassification,
    )
    response, model = generate_with_fallback(
        get_settings().gemini_reasoning_models, contents, config,
        stage="classification", upload_id=upload_id,
    )
    parsed = response.parsed
    if parsed is None:
        raise RuntimeError("Classification returned no parsed content.")
    return parsed, model
```

Every one of `contents`, `config`, and the `response.parsed` read is **Gemini-SDK-shaped, not provider-neutral**. `types.Part.from_bytes(mime_type="image/png")`, `types.GenerateContentConfig(response_schema=...)`, and `response.parsed` are all `google-genai` SDK constructs. A stage module does not build an abstract "image input" or "structured output request" that could be handed to a different SDK's client unmodified — it builds the literal Gemini request shape and hands it to `generate_with_fallback`, which itself calls `genai.Client(...).models.generate_content(...)` directly (line 246 of `gemini_router.py`).

### How "Gemini and DeepSeek are plugged into the same abstraction"

They are not, and cannot be, without new code. `generate_with_fallback`'s three positional parameters (`models`, `contents`, `config`) are typed `Any` in the signature, which is permissive at the type-checker level but not actually provider-neutral in practice: the function body calls `genai.Client(api_key=api_key)` unconditionally (line 243) — there is no branch, no provider-selection parameter, no registry lookup. Passing a DeepSeek-shaped `contents`/`config` into this function today would simply fail, because it gets handed straight to `google.genai.Client.models.generate_content`, which doesn't know what to do with it.

---

## 3. Request Flow

The real lifecycle, as implemented (not the four-tier "Provider Selection → Model Selection" shape the request template describes, because that shape doesn't exist here):

```
Stage call site (e.g. classify_question())
  ↓
Build Gemini-shaped `contents` + `config`
  ↓
generate_with_fallback(models, contents, config, stage=..., upload_id=...)
  ↓
GeminiKeyPool.current_key()  — read current key index (thread-safe)
  ↓
┌─── for each model in the caller's ordered model list: ───┐
│                                                             │
│  genai.Client(api_key=current_key)  — new client per attempt│
│    ↓                                                        │
│  client.models.generate_content(model, contents, config)    │
│    ↓                                                        │
│  ┌─ success ─────────────┐   ┌─ ClientError ───────────────┐│
│  │ record usage event     │   │ record usage event          ││
│  │ (success=True, real    │   │ (success=False, error_type) ││
│  │ usage_metadata tokens) │   │                              ││
│  │ return (response,model)│   │ is 429 RESOURCE_EXHAUSTED?  ││
│  └────────────────────────┘   │   yes → next model in list  ││
│                                │   no  → raise immediately   ││
│                                └──────────────────────────────┘│
└──────────────────────────────────────────────────────────────┘
  ↓ (only reached if every model in the list returned 429 for this key)
GeminiKeyPool.advance(key_index)  — compare-and-swap to next key
  ↓
  advanced? → restart the model loop against the new key
  no more keys? → raise the last ClientError
  ↓
Caller (e.g. classify_question) reads response.parsed
  ↓
Caller's own service layer (e.g. classification_service.py) applies the
result to a detached dataclass, then the main thread writes it onto the
real ORM object and commits.
```

**What is explicitly absent from this flow, compared to the template's implied shape:** there is no separate "Provider Selection" step (only one provider exists), no separate "API Key Selection" step distinct from the model loop (key selection happens once per `generate_with_fallback` call, at the top of the `while True:` loop, not per-request), and "Response Parsing" is not a distinct stage — it happens back in the calling stage module (`response.parsed`), not inside the router.

**Where retries actually live, and why there are two separate retry mechanisms that aren't the same thing:**

1. **Model/key fallback** (`generate_with_fallback`, described above) — triggers *only* on `429 RESOURCE_EXHAUSTED`. This is quota routing, not error recovery.
2. **Item-level retry** (`run_concurrent`, `app/core/parallel.py`) — a completely separate mechanism, one layer up, in each stage's *service* file (`workers/tasks.py` for extraction, `classification_service.py`, `validation_service.py`, `answer_key_service.py`). This retries the **entire** `generate_with_fallback` call from scratch (a fresh model/key walk) on **any** exception, up to `PAGE_MAX_RETRIES = 2` (extraction) or `QUESTION_MAX_RETRIES = 2` (the other three stages) — i.e. up to 3 total attempts per page/question. This is what catches transient network failures, a single-model hiccup that isn't quota-related, or any other one-off exception.

These two mechanisms are not layered on top of each other by any shared configuration — they're independently-tuned constants in different files, a deliberate choice documented in each stage module's own comments ("each stage's fallback loop stays untouched by the others, per instruction").

---

## 4. Configuration

### Environment variables (read via `pydantic-settings`, `Settings` class in `app/core/config.py`)

| Variable | Field | Default | Purpose |
|---|---|---|---|
| `GEMINI_API_KEY` | `gemini_api_key: str` | `""` | Single-key backward-compatible setting |
| `GEMINI_API_KEYS` | `gemini_api_keys: list[str]` | `[]` | JSON array — ordered rotation pool (see §8) |
| `GEMINI_EXTRACTION_MODELS` | `gemini_extraction_models: list[str]` | 11-model cost-first list, hardcoded | Extraction's fallback chain |
| `GEMINI_REASONING_MODELS` | `gemini_reasoning_models: list[str]` | 11-model quality-first list, hardcoded | Shared by Classification/Answer-Key/Validation |
| `RENDER_DPI` | `render_dpi: int` | `200` | Page-image render resolution for extraction |
| `QUESTION_CROP_DPI` | `question_crop_dpi: int` | `300` | Per-question crop resolution |
| `AI_PIPELINE_MAX_WORKERS` | `ai_pipeline_max_workers: int` | `5` | Concurrency (see below) |
| `AUTO_CHAIN_CLASSIFICATION` | `auto_chain_classification: bool` | `false` | Pipeline-orchestration flag |
| `AUTO_CHAIN_ANSWER_KEY` | `auto_chain_answer_key: bool` | `false` | Pipeline-orchestration flag |
| `AUTO_CHAIN_VALIDATION` | `auto_chain_validation: bool` | `false` | Pipeline-orchestration flag |
| `STALE_JOB_THRESHOLD_SECONDS` | `stale_job_threshold_seconds: int` | `300` | Job-liveness heuristic, not AI-call-specific but AI-job-specific |

### Provider configuration

There is exactly one provider config surface: the two Gemini API key settings above, resolved through `Settings.effective_gemini_api_keys()` — returns `gemini_api_keys` if non-empty, else a single-element list from `gemini_api_key`, else `[]`. There is no `PROVIDER=` selector variable anywhere; the provider is not configurable, it's hardcoded to Gemini at the import level (`from google import genai` in `gemini_router.py`).

### Model configuration

Two independent ordered lists (`gemini_extraction_models`, `gemini_reasoning_models`), both `list[str]` fields with Python-level defaults, both overridable via a JSON-array-shaped environment variable (no custom parsing — this is `pydantic-settings`' native list-from-env behavior). There is no per-stage model config beyond these two lists; Classification, Answer Key, and Validation all read the same `gemini_reasoning_models` list.

### Timeout

**No explicit timeout is configured anywhere in this codebase.** A full-codebase search for `timeout` (case-insensitive) inside `app/` returns exactly one match, in `app/core/storage.py` (unrelated — Supabase Storage retry backoff, not a Gemini call timeout). `genai.Client(api_key=api_key)` is constructed with no `http_options` or timeout override, so every Gemini call runs under whatever default the `google-genai` SDK ships with. This is a genuine configuration gap, flagged again in §13/§15.

### Retries

Covered in §3 — two separate constants, `PAGE_MAX_RETRIES = 2` (`workers/tasks.py`) and `QUESTION_MAX_RETRIES = 2` (duplicated as a local constant in `classification_service.py`, `validation_service.py`, and `answer_key_service.py` — three separate definitions of the same value, not a single shared config field). Neither is exposed as an environment variable; both are Python literals.

### Concurrency

`ai_pipeline_max_workers` (default 5) is the one shared concurrency knob, consumed by `app/core/parallel.py`'s `run_concurrent()` — a `ThreadPoolExecutor`-based bounded-concurrency executor used identically by all four stages' service layers. It bounds how many pages/questions are in flight at once; it does not bound how many Gemini API keys or models are tried per item (that's sequential within a single item's `generate_with_fallback` call).

---

## 5. Gemini Integration

**Where initialized:** `genai.Client(api_key=api_key)`, constructed fresh on every single attempt inside `generate_with_fallback`'s inner loop (`gemini_router.py`, line 243) — not a cached/reused client. This is a deliberate, documented choice, not an oversight: the code comment at that line explains that `Client.models` holds only a weak back-reference to its parent `Client`, so *chaining* (`genai.Client(...).models.generate_content(...)` without binding to a local variable) lets the temporary client get garbage-collected — and its `__del__` closes the underlying `httpx` client — before the call completes, causing a deterministic `RuntimeError: Cannot send a request, as the client has been closed.` The fix (binding to a local `client` variable first) is applied at every call site.

**SDK:** `google-genai` (`from google import genai`), the `google.genai.types` module for `Part`/`GenerateContentConfig`, and `google.genai.errors.ClientError` for error handling. Version constraint in `requirements.txt`: `google-genai>=1.0`.

**Model fallback:** described fully in §2/§3 — an ordered list per stage-family, advanced only on `429 RESOURCE_EXHAUSTED`, one shared implementation (`generate_with_fallback`).

**Retry logic:** two-tier, described in §3.

**Quota handling:** `_is_quota_exhausted(exc)` checks `exc.code == 429 and exc.status == "RESOURCE_EXHAUSTED"` — the specific status string Gemini returns for both daily and per-minute quota exhaustion (the code does not currently distinguish between the two; both trigger the same fallback path). This is a narrow, intentional check — any other 4xx/5xx does **not** trigger fallback and raises immediately, per the project's own stated principle (found repeated verbatim across every stage module's docstring): *"never silently paper over a real extraction/classification/validation/answer-key failure."*

**Error handling:** see §9 for the full enumerated list. At the SDK boundary, exactly one exception type is treated specially (`ClientError`, and only its `429 RESOURCE_EXHAUSTED` case); every other exception type (network errors, JSON/schema violations surfaced as `response.parsed is None`, etc.) propagates up through the stage module's own `if parsed is None: raise RuntimeError(...)` check or straight through unhandled.

---

## 6. DeepSeek Integration

**Status: NOT IMPLEMENTED.**

There is no DeepSeek SDK dependency in `requirements.txt`, no DeepSeek client construction anywhere in `app/` or `workers/`, no `DEEPSEEK_API_KEY` or any DeepSeek-related setting in `app/core/config.py` or `.env.example`, no DeepSeek model name string anywhere in the codebase, and no DeepSeek references in any of the project's own markdown documentation (`PRD.md`, `Architecture.md`, `Rules.md`, `Phases.md`, `Design.md`, `Memory.md`). A full case-insensitive search of `apps/` and every `*.md` file in the repository for the string `deepseek` returns zero matches.

None of the following can be answered truthfully, because none of it exists:
- Where DeepSeek is initialized
- SDK or REST API used
- Authentication mechanism
- Model names
- Request format
- Response parsing
- Vision support
- Structured output support
- Streaming support
- Retry logic

This section is left as an explicit gap rather than filled with plausible-sounding invented details, per the instruction governing this document's revised scope.

---

## 7. Compatibility Matrix

| Stage | Gemini | DeepSeek | Notes |
|---|---|---|---|
| Extraction | ✅ Fully implemented, live, verified against real 180-question papers | ❌ Not implemented | No DeepSeek code exists to evaluate for a replace/fallback role |
| Classification | ✅ Fully implemented, live, verified | ❌ Not implemented | Same |
| Answer Key Generation | ✅ Fully implemented, live, verified | ❌ Not implemented | Same |
| Validation | ✅ Fully implemented, live, verified | ❌ Not implemented | Same |

DeepSeek does not "partially" replace Gemini in any stage — it is absent from all four. There is nothing to compare a replacement against; this matrix exists to state that fact plainly rather than to imply a partial or in-progress integration.

---

## 8. Fallback Logic

**Provider fallback:** does not exist. There is one provider. If Gemini is fully down (not just quota-exhausted — e.g. a genuine outage returning 5xx), the pipeline has no fallback provider to switch to; a 5xx is treated as a non-quota error and raises immediately (see §5/§9), which then surfaces as a failed page/question in the owning job, not a silent provider switch.

**Model fallback:** exhaustively covered in §2/§3/§5. One ordered list per stage-family (`gemini_extraction_models`, `gemini_reasoning_models`), walked strictly on `429 RESOURCE_EXHAUSTED`.

**API key rotation:** `GeminiKeyPool` (§2). Forward-only, thread-safe via a compare-and-swap `advance(from_index)` method specifically designed so that two worker threads exhausting the same key at the same instant cannot cause the pool to skip a key (verified by a dedicated unit test, `test_pool_advance_is_race_safe_never_skips_a_key`). The pool is a **process-wide singleton** — its rotation state persists for the lifetime of a Celery worker process (`--pool=solo`, long-lived), meaning an exhausted key stays skipped for every subsequent job in that process, not just the rest of the call that exhausted it. It resets only on worker restart.

**Retry hierarchy** (full picture, combining §3 and §4):

```
Item-level retry (run_concurrent, up to 3 total attempts)
  └── generate_with_fallback (one call per attempt)
        └── Key loop (GeminiKeyPool — N keys, however many configured)
              └── Model loop (per key — 11 models, per the stage's list)
                    └── One genai.Client(...).models.generate_content(...) call
```

Worst-case request volume for a single item, with the default 11-model chains and only the currently-configured single key: `3 attempts × 11 models × 1 key = 33 requests`, all but the last necessarily failing with `429`.

**Flowchart:**

```
                         ┌─────────────────────────┐
                         │  Item-level attempt N    │
                         │  (N = 1..3, run_concurrent)│
                         └────────────┬─────────────┘
                                      │
                         ┌────────────▼─────────────┐
                         │ generate_with_fallback()  │
                         │ starts at pool's current  │
                         │ key index                 │
                         └────────────┬─────────────┘
                                      │
                    ┌─────────────────▼──────────────────┐
                    │  for model in models[current..end]: │
                    │     call Gemini with (key, model)   │
                    └───┬─────────────────────────────┬───┘
                        │                              │
                 success│                       429 RESOURCE_EXHAUSTED
                        │                              │
                        ▼                    more models left in list?
              ┌──────────────────┐                     │
              │ record usage,     │            yes ─────┴───── no
              │ return response   │             │              │
              └──────────────────┘        next model     every model
                                            in list         exhausted
                                                              for this
                                                                key
                                                                 │
                                                    ┌────────────▼────────────┐
                                                    │ pool.advance(key_index) │
                                                    └────────────┬────────────┘
                                                                 │
                                                    advanced?         no more
                                                       │                keys?
                                                  ┌────┴────┐            │
                                                  │ restart │            ▼
                                                  │ model   │     raise last
                                                  │ loop at │     ClientError
                                                  │ new key │     (bubbles to
                                                  └─────────┘   item-level retry
                                                                  or final failure)
                        │
              non-quota error (any other exception)
                        │
                        ▼
                 raise immediately
              (no fallback, no rotation)
```

---

## 9. Error Handling

| Error | Handled? | Where | Behavior |
|---|---|---|---|
| `429 RESOURCE_EXHAUSTED` (quota, daily or per-minute — not distinguished) | ✅ | `gemini_router.py`, `_is_quota_exhausted` | Falls back to next model, then next key |
| Any other `ClientError` (4xx/5xx) | ✅ (as "do not swallow") | `gemini_router.py` | Raises immediately, no fallback |
| `response.parsed is None` (schema validation failure / malformed structured output) | ✅ | Each stage module (`extractor.py`, `classifier.py`, `validator.py`, `answer_key.py`) | Raises a stage-specific `RuntimeError` (e.g. `"Classification returned no parsed content."`) |
| Zero-questions-extracted from a content page | ✅ | `app/ai_pipeline/extractor.py`, `ExtractionQualityError` | A confidently-empty result is treated as a failure, not a success — triggers the item-level retry, not silently accepted (this was a real production bug found and fixed earlier in the project's history: an empty array previously sailed through as "succeeded") |
| Per-question-type structural mismatch (e.g. `match_following` missing `list_i`/`list_ii`) | ✅ | `extractor.py`, `_validate_question_structure` | Same `ExtractionQualityError` path |
| Transient network failure (connection reset, timeout at the OS/socket level) | ⚠️ Partially | Item-level retry (`run_concurrent`) | Caught as "any other exception," retried up to 3 total attempts — but only because it's *any* exception, not because it's specifically recognized as transient. No exponential backoff, no jitter — immediate retry. |
| Provider (Gemini) fully unavailable | ⚠️ Indistinguishable from "any other exception" | Item-level retry | No dedicated handling; a full outage looks the same as a single malformed response to this code |
| Invalid JSON from the model | ✅ (surfaces as the "malformed response" case above) | Google SDK auto-parses via `response_schema`; a parse failure results in `response.parsed is None` | Same handling as any other malformed response |
| Timeout | ❌ Not explicitly handled | — | No timeout is configured (§4); an SDK-default timeout, whatever it is, applies uniformly and is not distinguished from other network failures in the retry logic |
| DeepSeek-specific errors (rate limit, auth, model-not-found, etc.) | ❌ N/A | — | No DeepSeek integration exists |

---

## 10. Logging

**Provider logging:** implicit only — since there is one provider, no log line names "Gemini" as a distinguishing fact. The logger name itself (`conceptdna.gemini_router`) encodes the provider.

**Model logging:** yes, extensively. Every fallback event logs the exhausted model and the one it's falling back to (`logger.warning("key=#%d model=%s exhausted, falling back to %s", ...)`); every successful call logs at `DEBUG` (`"key=#%d model=%s succeeded"`); the winning model is also persisted per-question in `Question.extra` (see §11) and per-call in `ai_usage_events.model`.

**API key index logging:** yes — `key_index` (an integer, 0-based) appears in every log line and every `ai_usage_events` row. **The actual key value is never logged anywhere** — confirmed by inspection of every `logger.warning`/`logger.debug` call in `gemini_router.py`; none interpolate `api_key`.

**Job logging:** each of the four job tables (`extraction_jobs`, `classification_jobs`, `validation_jobs`, `answer_key_jobs`) tracks `status`, `questions_done`/`pages_done`, `questions_retried`, `failed_questions`/`failed_pages` (a JSONB array of `{question_id/page_number, error, attempts}`), `error_message`, `last_progress_at`, `started_at`, `finished_at`. This is job-orchestration logging (persisted to Postgres), separate from Python's `logging` module output.

**Cost logging:** yes, as of this session — `ai_usage_events.estimated_cost_usd`, computed per-call from real token counts via `app/ai_pipeline/gemini_pricing.py`'s hardcoded per-model price table. Costed only for successful calls (failed/429 attempts get `estimated_cost_usd = NULL`, correctly reflecting that a rejected request isn't billed).

**Latency logging:** yes — `ai_usage_events.response_time_ms`, measured via `time.monotonic()` bracketing each individual `generate_content` call (not the full `generate_with_fallback` call, which could span many attempts — each attempt gets its own row and its own latency).

**What is not logged:** structured, queryable logs of the Python `logging` output itself (it goes to whatever handler the Celery worker process is configured with — stdout, per the observed worker startup behavior — not to a structured log store); no correlation ID threading a single logical "classify this question" request through its possibly-multiple retry attempts in the `ai_usage_events` table (each attempt is a standalone row; grouping them requires matching on `upload_id` + `stage` + timestamp proximity, not an explicit request ID).

---

## 11. Database Changes

### `questions` table — AI-provenance-relevant columns

| Column | Type | Purpose |
|---|---|---|
| `confidence_score` | `float`, nullable | Overall confidence — `min()` of the four sub-scores below, computed by `app/ai_pipeline/confidence.py`'s `compute_overall_confidence()` |
| `extraction_confidence` | `float`, nullable | Extraction stage's own confidence |
| `classification_confidence` | `float`, nullable | Classification stage's own confidence |
| `validation_confidence` | `float`, nullable | Validation stage's own confidence |
| `answer_key_confidence` | `float`, nullable | Answer-key stage's own confidence |
| `extraction_model` | `string`, nullable | Which model produced the extraction — the only *dedicated column* for model provenance; the other three stages record their model inside `extra` (below), not a dedicated column — an inconsistency, not a deliberate design |
| `extra` (SQL column name `metadata`, mapped to Python attribute `extra` because `metadata` is reserved on SQLAlchemy declarative classes) | `JSONB`, nullable | Catch-all for everything else: `extra["classification"] = {model, model_confidence, uncertainty_notes}`, `extra["validation"] = {model, is_complete, all_options_present, ...}`, `extra["answer_key"] = {model, model_confidence, correct_option_order_index, is_ambiguous, explanation, reasoning, confidence_reasons, needs_priority_review}`, `extra["crop_source"]` (`"embedded"` \| `"yolo"` \| `"full_page"`), `extra["needs_priority_review"]` |
| `upload_id`, `source_page_number`, `source_question_number` | provenance to the source PDF, not the AI call itself | |

**Reasoning storage:** only the answer-key stage stores a "reasoning" field (`extra["answer_key"]["reasoning"]`, the fuller admin-facing derivation, distinct from `explanation`, the short student-facing text). Classification and Validation store structured judgments (booleans, short notes) but not a comparable free-text reasoning trace.

### `ai_usage_events` table (new this session, migration `0011`)

| Column | Type | Purpose |
|---|---|---|
| `id` | UUID PK | |
| `created_at` | timestamptz | |
| `stage` | enum (`extraction`, `classification`, `answer_key`, `validation`) | |
| `upload_id` | UUID, nullable, FK → `uploads.id` **ON DELETE SET NULL** (deliberately not CASCADE — see the migration's own comment: a usage/cost event is a financial record and should survive the source upload being deleted, unlike an orphaned `Question` row) | |
| `key_index` | int | Which API key served the call |
| `model` | string | |
| `input_tokens` / `output_tokens` | int, nullable | Real values from the API response's own `usage_metadata`, not estimated — `NULL` for failed calls |
| `images_sent` | int | |
| `response_time_ms` | int | |
| `estimated_cost_usd` | numeric(12,8), nullable | |
| `success` | bool | |
| `error_type` | string, nullable | Exception class name for failed attempts |

### Four job tables (`extraction_jobs`, `classification_jobs`, `validation_jobs`, `answer_key_jobs`)

Each independently tracks `status` (a per-table enum: `queued`, `running`, `paused`, `succeeded`, `failed`, `cancelled`), `celery_task_id`, `upload_id` (nullable, `ON DELETE SET NULL`), progress counters, `failed_questions`/`failed_pages` (JSONB), `error_message`, and three timestamps (`created_at`, `started_at`, `finished_at`, plus `last_progress_at` used for stale-job detection). No column in any of these four tables records *which provider* ran the job — only *which model(s)*, indirectly, via the per-question `extra` fields once the job completes.

**No column anywhere in the schema references "DeepSeek" or is provider-name-typed in a way that would need to change to support a second provider.** Every provenance field that names a model stores a free-form string (`extraction_model: String`, `extra["classification"]["model"]`, etc.) — a DeepSeek model name would fit into these columns unmodified, purely because they're untyped strings, not because any abstraction was built for it.

---

## 12. Cost Comparison

**Gemini:** real, measured figures (from this project's own cost-analysis report, built from `count_tokens` measurements against actual prompts/images and real model output sampled from the database):

- **Cost/PDF (180 questions), typical:** ~$0.428 (realistic model-landing distribution under real quota pressure — mostly lite-tier models)
- **Cost/PDF, best-tier:** ~$1.811 (if the first-choice model in each chain always had quota)
- **Requests/PDF, best case (no retries):** 560 (20 extraction + 180×3 for classification/answer-key/validation)
- **Requests/PDF, worst case:** up to 18,480 (560 items × up to 33 requests each under full retry/fallback exhaustion, per the currently-configured single key)
- **Latency:** highly variable and quota-dependent — observed real runs this session ranged from single-digit seconds per item (quota available) to over a minute per item under heavy fallback cascading (e.g. one real 132-question classification job took 30 minutes wall-clock for effectively zero successful results during a quota-exhausted window)
- **Quality trade-offs:** documented per-model in this project's own validation/answer-key runs — top-tier models (`gemini-2.5-pro`) were not observed to be meaningfully more accurate than lite-tier fallbacks on the questions checked, though the sample size for that comparison is small (spot-checks, not exhaustive)

**DeepSeek: no comparison is possible.** There is no DeepSeek integration to measure cost, latency, or quality against. Any number presented here for DeepSeek would be invented, not measured, and is deliberately omitted rather than estimated from public pricing pages disconnected from this codebase's actual prompts/images/output shapes.

---

## 13. Production Readiness Review

**Strengths**

- The 429-only fallback discipline (never silently retrying a *real* failure as if it were a quota issue) is consistently applied across all four stages and is directly traceable to a stated project principle, not an accidental pattern.
- `ExtractionQualityError`'s existence — a confidently-empty or structurally-wrong result is treated as a failure, not a silent success — closes a real bug class the project found in its own production data (documented: 4 of 18 pages once returned validly-parsed-but-empty results and were silently accepted before this fix).
- `GeminiKeyPool.advance()`'s compare-and-swap design correctly handles concurrent exhaustion from multiple worker threads without skipping a key — verified by a dedicated test, not just asserted.
- Usage/cost tracking (`ai_usage_events`) is comprehensive (every attempt, success or failure, with real token counts) and correctly designed to survive upload deletion (deliberate `ON DELETE SET NULL`, distinct from the `Question` table's `CASCADE`).
- 13 unit tests exist for the router/key-pool logic, covering the specific scenarios that matter (single-key backward compatibility, multi-key rotation, transient-vs-permanent failure distinction, race-safety).

**Weaknesses**

- **No timeout configured anywhere** (§4/§9) — a hung connection relies entirely on the SDK's undocumented (from this codebase's perspective) default.
- **`QUESTION_MAX_RETRIES = 2` is defined three separate times** (`classification_service.py`, `validation_service.py`, `answer_key_service.py`) as independent local constants with identical values — not a shared config field. A future change to retry count requires editing three files correctly, not one.
- **A fresh `genai.Client` is constructed on every single attempt**, not pooled/reused — functionally correct (and deliberately so, per the documented garbage-collection bug it works around) but means connection setup cost is paid on every retry and every model-fallback hop, compounding under heavy fallback cascading.
- **No distinction between daily-quota and per-minute-quota 429s** — both trigger identical model-fallback behavior, even though a per-minute limit would likely clear on its own within seconds without needing to burn through 10 other models first.
- **`extraction_model` is a dedicated column but `classification`/`validation`/`answer_key` models live only inside JSONB** — an inconsistent provenance pattern that makes model-usage queries harder for three of the four stages (requires JSONB path queries instead of a plain indexed column).

**Scalability concerns**

- The key pool is a **per-process singleton with in-memory-only state**. In a multi-worker deployment (more than one Celery worker process), each process has its own independent `GeminiKeyPool`, each starting at key index 0 and advancing independently — meaning key exhaustion state is not shared across workers. Two workers could each be hammering key #1 with 429s while a single shared pool would have already moved both to key #2. This was not a problem this session because only one worker process was ever run at a time, but it is a real scaling limitation.
- `ai_pipeline_max_workers = 5` is a single global concurrency knob shared by all four stages — there's no per-stage tuning (e.g. extraction, which sends much larger requests, using the same concurrency as text-only classification).

**Maintainability**

- The centralization done this session (`generate_with_fallback` replacing four near-identical loops) is a genuine, measurable improvement — before it, any change to fallback behavior required editing four files identically; now it's one.
- The four stage modules remain a very close copy-paste of each other in structure (build `contents`, build `config`, call the router, check `response.parsed is None`) — this is a reasonable, small amount of remaining duplication, not a serious concern, but is worth naming (see §14).

**Security concerns**

- API keys are read from environment variables via `pydantic-settings`, never hardcoded — correct practice.
- Confirmed by direct inspection: no log statement anywhere in `gemini_router.py` interpolates the actual key value, only `key_index` — the "never log the key" requirement from earlier in this project's history is genuinely honored in the code, not just claimed.
- No secrets appear in any of the four job tables or `ai_usage_events`.

**Performance concerns**

- Worst-case request volume (§8, up to 33 requests per item under full exhaustion) is a real, observed-in-production pattern this session, not a theoretical worst case — it directly caused multi-minute-per-job latency during real quota pressure.
- No caching of repeated content: the same crop image is sent independently to both Answer-Key and Validation as two entirely separate API calls with no reuse of Gemini's context-caching capability (a real, available optimization, not yet used).

---

## 14. Code Quality Review

**Duplicated logic**

- `QUESTION_MAX_RETRIES = 2` defined identically in three files (noted above) — the clearest concrete duplication.
- The four stage modules' "build contents → build config → call router → check `parsed is None` → raise" shape is duplicated four times with only field names changing. This is bounded, deliberate duplication (each stage's docstrings explicitly say this is intentional, to keep fallback chains independently tunable per stage) rather than accidental copy-paste — but it does mean a cross-cutting change (e.g. adding a fifth stage, or changing how "no parsed content" is handled everywhere) touches four files.
- Two crop-fetching services (`validation_service.py`, `answer_key_service.py`) independently implement near-identical "detached dataclass snapshot, fetch crop bytes concurrently, apply results back on the main thread" logic — not examined byte-for-byte in this pass, but structurally similar enough to be worth a dedicated look.

**Dead code**

- None found in the AI provider layer itself as of this review — a previous dead-code finding (an unreachable trailing `raise RuntimeError("All Gemini models exhausted...")` after each stage's fallback loop) was identified and removed as part of this session's `generate_with_fallback` centralization.

**Tight coupling**

- `generate_with_fallback` is tightly coupled to the `google-genai` SDK's exact exception type (`google.genai.errors.ClientError`) and exact response shape (`response.usage_metadata.prompt_token_count`, `.candidates_token_count`, `.thoughts_token_count`) — appropriate for a Gemini-only router, but this is precisely the coupling that would need to be abstracted away for a second provider to share this function, and it currently is not.
- The four stage modules are coupled to Gemini-specific request-building (`types.Part.from_bytes`, `types.GenerateContentConfig(response_schema=...)`) directly in their own bodies, not behind any intermediate representation.

**Abstraction leaks**

- `generate_with_fallback` returns the raw Gemini SDK response object (not a normalized `{parsed, usage, model}` value) — every caller reaches into `response.parsed` and `response.usage_metadata` directly, meaning the SDK's response shape leaks all the way up through every one of the four stage modules.
- `_count_images()` (`gemini_router.py`) introspects the `contents` list looking for `.inline_data.mime_type` — a Gemini-SDK-specific attribute path — inside what is nominally the "provider router," the one place that might have been provider-neutral.

**Unnecessary complexity**

- None identified that rises above what the problem (quota-aware fallback + key rotation, with usage tracking) actually requires. The `GeminiKeyPool.advance()` compare-and-swap logic looks more elaborate than a naive `+= 1` at first read, but it exists to fix a real, specific race condition (verified by a dedicated test) — not complexity for its own sake.

**Provider-specific assumptions baked into the "shared" layer**

This is the single most important finding for anyone considering adding a second provider: `generate_with_fallback`, despite its name suggesting a generic router, assumes throughout its body that:
1. The client type is `genai.Client`.
2. Errors surface as `google.genai.errors.ClientError` with a `.code` and `.status`.
3. Quota exhaustion is specifically `429` + `"RESOURCE_EXHAUSTED"` (Gemini's exact vocabulary).
4. Successful responses expose `.usage_metadata.prompt_token_count` / `.candidates_token_count` / `.thoughts_token_count`.
5. `contents` items expose `.inline_data.mime_type` for image detection.

None of these are guarded behind an interface; they are direct attribute accesses and a direct SDK class import at the top of the file.

---

## 15. Suggested Improvements

**High priority**

1. **Configure an explicit timeout** on `genai.Client` construction, sourced from a new `Settings` field (e.g. `gemini_request_timeout_seconds`), rather than relying on an unstated SDK default — directly closes the gap named in §4/§9/§13.
2. **Consolidate `QUESTION_MAX_RETRIES`/`PAGE_MAX_RETRIES` into a single `Settings` field** (or two, if the extraction/other-three-stages distinction is worth keeping) instead of three independent hardcoded copies — removes a real "fix it in three places" maintenance trap.
3. **If a second provider is ever genuinely planned** (this document takes no position on whether DeepSeek specifically should be that provider), introduce a real seam before writing any provider-specific code: a normalized `{parsed, usage, model, provider}` return type instead of the raw SDK response, and an explicit `provider` parameter or registry rather than the current hardcoded `genai.Client(...)` call — this is a genuine, moderate-sized refactor, not a config change.

**Medium priority**

4. Make the daily-vs-per-minute quota distinction explicit (Gemini's 429 responses include `quotaId` values like `GenerateRequestsPerDayPerProjectPerModel-FreeTier` vs `...PerMinute...` in the error detail — already visible in this project's own captured error payloads) so a per-minute limit can retry the *same* model after a short backoff instead of immediately burning through the rest of the fallback chain.
5. Give `extraction_model`-style dedicated-column provenance to the other three stages, or conversely move `extraction_model` into `extra` for consistency — pick one pattern rather than the current split.
6. Cache the crop image across Answer-Key and Validation (they currently send the identical image as two fully independent calls) — a real, available Gemini capability (context caching) not yet used.
7. Make the `GeminiKeyPool` shareable across worker processes (e.g. via Redis) if multi-worker deployment is planned — currently a real scaling gap, not yet a problem only because this project has run one worker process at a time.

**Low priority**

8. Reduce the four stage modules' structural duplication by extracting the shared "build request, call router, unwrap `.parsed`" shape into one more layer of shared helper — bounded value, since the current duplication is deliberate and stage-specific tuning is a real requirement, not just an oversight.
9. Add a correlation ID to `ai_usage_events` so all attempts belonging to one logical "answer this question" call can be grouped without inferring it from `upload_id` + `stage` + timestamp proximity.

---

## 16. Final Verdict

**Is the provider abstraction clean?**
For what it actually is — a Gemini-internal model/key router — yes, it's clean, well-tested, and a genuine improvement over the four-times-duplicated version it replaced. It is **not** a provider abstraction in the sense the review's own template implies (no interface, no factory, no provider-neutral request/response type). Calling it a "provider abstraction" overstates what exists; "Gemini call router" is the accurate name.

**Can another provider (OpenAI, Anthropic, etc.) be added with minimal changes?**
No. `generate_with_fallback` would need real changes, not configuration: the exception-type check, the response-unwrapping (`.parsed`, `.usage_metadata`), the image-detection helper, and the direct `genai.Client(...)` construction are all Gemini-specific and un-guarded by any interface. Each of the four stage modules would also need changes, since they build Gemini-SDK-shaped `contents`/`config` objects directly. This is a real, moderate engineering effort (§15, item 3) — not a config flag.

**Is DeepSeek integrated in a production-ready manner?**
DeepSeek is not integrated at all. There is nothing to assess for production-readiness.

**Would you approve this implementation for production?**
The **Gemini integration itself** — as a single-provider system — is close to production-ready with the fixes in §15's High-priority list (timeout, retry-constant consolidation) but has one structural gap worth resolving first (below). The **multi-provider claim implied by this review's original title** cannot be approved, because it doesn't exist.

**If not, what must be fixed first?**
1. Set an explicit request timeout before treating this as production-ready for any deployment scale — an unbounded default timeout under real network conditions is the single clearest gap found in this review.
2. If DeepSeek (or any second provider) is a genuine near-term requirement, that is new feature work, not a configuration change or a documentation task — it should be scoped and built explicitly, starting from a real interface boundary (§15, item 3), rather than assumed to already exist.
