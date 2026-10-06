from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    supabase_url: str
    supabase_service_role_key: str
    cors_origins: list[str] = ["http://localhost:3000"]
    # Used only to build the parental-consent verification link
    # (app/auth/consent.py) — no email provider is wired up yet, so this
    # link is surfaced to Admin for manual relay, not emailed automatically.
    frontend_base_url: str = "http://localhost:3000"

    # --- Phase 2: ingestion pipeline ---
    # Optional so the API still boots for auth-only work before these exist.
    celery_broker_url: str = ""
    celery_result_backend: str = ""

    # Interim (see Memory.md): Supabase Storage bucket instead of R2, until R2
    # credentials arrive. R2_* settings live here when that switch happens.
    supabase_storage_bucket: str = ""

    # Interim (see Memory.md): Gemini instead of OpenAI, until OpenAI
    # credentials arrive. gemini-3.6-flash was verified live against the real
    # sample paper (all 10 questions on page 2 read correctly, including the
    # collapsed-word-spacing and image-option cases) but its free-tier quota
    # is only 20 requests/day. Quota is metered per-model, so
    # gemini_extraction_models is an ordered fallback chain: extractor.py
    # tries each in turn and only advances on a 429 RESOURCE_EXHAUSTED — any
    # other error still raises immediately, per Rules.md (never silently
    # paper over a real extraction failure). Order favours flash-lite models
    # first (cheapest/fastest, and per user direction 2026-07-31), ending
    # with the highest-fidelity gemini-3.6-flash as the last resort.
    gemini_api_key: str = ""
    # Ordered pool of API keys for automatic rotation (app/ai_pipeline/
    # gemini_router.py) — when every model in a stage's fallback chain
    # returns 429 RESOURCE_EXHAUSTED for the current key, the router
    # switches to the next key here and retries the same model chain from
    # its start. Same list-of-strings-from-JSON-env convention as
    # gemini_extraction_models/gemini_reasoning_models below, so it needs no
    # special parsing. Empty by default — effective_gemini_api_keys() falls
    # back to the single gemini_api_key above, so existing single-key setups
    # work unchanged with zero config migration.
    gemini_api_keys: list[str] = []
    # The gemini-2.0-flash family is retired: verified live 2026-10-06 that
    # no configured key lists it any more, so every call to it was a wasted
    # 404 before the next model was tried. Removed from both chains below
    # (gemini_pricing.py keeps its prices for historical usage rows).
    gemini_extraction_models: list[str] = [
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
        "gemini-2.5-flash-lite",
        "gemini-flash-lite-latest",
        "gemini-2.5-flash",
        "gemini-flash-latest",
        "gemini-3.6-flash",
    ]
    # Same fallback-chain mechanism as gemini_extraction_models, used by the
    # classification/solver/verifier/unified passes. Still quality-first
    # (Architecture.md: a wrong subject/chapter/topic silently corrupts a
    # student's weakness profile, so no lite model near the front) — but
    # gemini-3.6-flash leads: verified live that on the current free-tier
    # keys gemini-3.5-flash / gemini-3-flash-preview / gemini-2.5-pro are
    # effectively unavailable (quota exhausted or not granted to these
    # keys), while 3.6-flash serves. Leading with a working top model means
    # each call hits it immediately instead of burning three failed
    # attempts per key first, and — when 3.6-flash's per-key quota does
    # run out — the chain reaches its end sooner so GeminiKeyPool rotates
    # to the next fresh key instead of thrashing on key #0. The
    # historically-first models stay next in line for when their quota
    # returns.
    gemini_reasoning_models: list[str] = [
        "gemini-3.6-flash",
        "gemini-flash-latest",
        "gemini-3.5-flash",
        "gemini-3-flash-preview",
        "gemini-2.5-pro",
        "gemini-2.5-flash",
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
        "gemini-2.5-flash-lite",
    ]

    # Cross-call cooldown for a (key, model) pair just observed unavailable
    # — an efficiency layer on top of generate_with_fallback's per-call
    # fallback: without this, every single call independently re-discovers
    # the same dead/exhausted models from scratch (real, measured: 1,326 of
    # the AI HTTP attempts in a 100-question audit run were spent retrying
    # a handful of models that never once succeeded that run — see
    # Memory.md). Two separate durations since the two causes recover on
    # very different timescales: a 404 "model unavailable for this key"
    # (per-project entitlement) doesn't self-heal within a run and needs a
    # long cooldown; a 429 quota-exhausted model was observed to still
    # occasionally succeed (bursty small quota window), so it needs a short
    # cooldown to get a fair chance again soon rather than being written
    # off. Does not remove any model from the chains above or change which
    # errors trigger fallback — see gemini_router.py's ModelCooldownTracker.
    gemini_model_cooldown_unavailable_seconds: float = 3600.0
    gemini_model_cooldown_quota_seconds: float = 60.0

    # Page render resolution for vision extraction. 200 DPI verified legible
    # on the sample NEET paper incl. superscripts like "m s^-2"; 150 is not
    # reliably so.
    render_dpi: int = 200

    # Resolution for per-question crops (app/ai_pipeline/crop_provider.py).
    # Higher than render_dpi: the sample paper's own embedded question-block
    # images are ~300 DPI equivalent at their physical size on the page —
    # rendering the clip at 300 matches or exceeds that, satisfying "extract
    # at original quality" without needing extract_image()'s broken SMask path.
    question_crop_dpi: int = 300

    # Shared bounded-concurrency setting for I/O-bound AI pipeline stages
    # (app/core/parallel.py) — page extraction today, question classification
    # and any future stage (summaries, tagging, ...) once built.
    ai_pipeline_max_workers: int = 5

    max_upload_mb: int = 50

    # Configurable pipeline-orchestration layer (Memory.md, deferred since
    # Phase 2 planning until now): each stage (extraction, classification,
    # validation) stays independently callable either way — these only
    # control whether finishing one automatically queues the next. Default
    # False preserves today's manual-trigger-per-stage behavior; flip on via
    # env once auto-chaining is actually wanted. Deliberately two separate
    # flags, not one, since a paper's owner may want e.g. auto-classification
    # but still want to manually decide when to spend validation's Gemini
    # calls.
    auto_chain_classification: bool = False
    auto_chain_answer_key: bool = False
    auto_chain_validation: bool = False

    # Unified AI Processing (Phase 1, additive): one call replaces the
    # classification+answer-key+validation trio above. Kept as a separate
    # flag alongside the three existing ones (not a replacement for them
    # yet) so the legacy pipeline stays fully runnable during the
    # verification window. See app/ai_pipeline/unified_service.py.
    auto_chain_unified: bool = False

    # Classification batching (optimization plan, 2026-08-04): 1 (default)
    # = today's one-question-per-call behavior, completely unchanged. >1 =
    # classify that many questions in a single call (app/ai_pipeline/
    # classifier.py:classify_questions_batch), reducing call count roughly
    # proportionally. Off by default until benchmarked against the
    # unbatched path — see scripts/benchmark_classification_batching.py.
    classification_batch_size: int = 1
    # Below this overall confidence_score, a unified-processed question gets
    # a real independent second validation pass (the existing, unmodified
    # validate_question()) rather than trusting its own self-validation —
    # self-critique in the same call that generated the answer lacks the
    # "fresh eyes" of an independent pass. Configurable per user direction.
    unified_second_validation_threshold: float = 0.90

    # --- Phone verification (MSG91 OTP Widget) ---
    # Server-only account authkey, used exclusively to re-verify a widget
    # access-token against MSG91 (app/services/msg91.py) — never sent to
    # the browser. The widget itself (widgetId + tokenAuth) is frontend
    # config (NEXT_PUBLIC_*, apps/web/.env.local) and lives outside this
    # backend Settings object entirely.
    msg91_auth_key: str = ""
    # Rate-limit window for POST /auth/phone/verify, enforced from the
    # phone_verification_attempts ledger — MSG91's widget already owns
    # OTP-level resend/expiry/attempt limits (configured in their
    # dashboard), so this only guards our own endpoint against being
    # hammered with garbage access-tokens.
    phone_verification_max_attempts: int = 5
    phone_verification_window_minutes: int = 10

    # Independent answer-key verification (Memory.md's verification-
    # architecture entry): off by default, same convention as every other
    # AUTO_CHAIN_* flag — an admin opts in per-upload/system-wide via
    # POST /admin/verification-jobs either way, exactly like the legacy
    # per-stage jobs.
    auto_chain_verification: bool = False
    # Cost-layering (see app/ai_pipeline/verification_service.py): the
    # independent AI verifier call is skipped — settled by independent-solve
    # + symbolic proof alone — only when the deterministic check
    # unambiguously matches the solver's own pick AND the solver's own
    # confidence is at or above this threshold. Same pattern/precedent as
    # unified_second_validation_threshold above, just gating the verifier
    # call by SKIPPING it when confidence is high enough, rather than only
    # adding a call when confidence is low.
    verification_verifier_skip_threshold: float = 0.90
    # Reproducibility knobs for the solver/verifier calls specifically (not
    # applied to extraction/classification/answer-key/validation — those
    # are unchanged). temperature=0 is the lowest Gemini exposes (removes
    # most sampling randomness at generation time); seed is Gemini's own
    # "best-effort" reproducibility parameter — the provider does NOT
    # guarantee bit-identical output even with both set (large-model
    # inference has real sources of non-determinism beyond sampling, e.g.
    # batching/routing effects), so this minimizes unnecessary variation,
    # it does not claim determinism. See app/ai_pipeline/solver.py.
    verification_temperature: float = 0.0
    verification_seed: int = 42

    # --- Phase 3: payment gateway (Razorpay, app/billing/) ---
    # Test-mode keys until Vansh provides them (see .env.example) — the app
    # boots fine with these blank; only POST /billing/orders and the
    # webhook actually need them, and fail loudly via settings.require(...)
    # if called before they're set, same pattern as the Gemini keys above.
    razorpay_key_id: str = ""
    razorpay_key_secret: str = ""
    # Separate from key_secret — this signs webhook payloads specifically
    # (configured in the Razorpay dashboard's Webhooks section, not the API
    # Keys section), so it must never be confused with or reused as the API
    # secret above.
    razorpay_webhook_secret: str = ""

    # --- Phase 4: confirmation email (Resend, app/services/email.py) ---
    # From the Resend dashboard's API Keys page. Blank until Vansh provides
    # it — POST /billing/webhook fails loudly (not silently) via
    # settings.require(...) when it tries to send without this set, same
    # pattern as every other interim credential in this file.
    resend_api_key: str = ""
    # Must be a sender address on a domain verified in Resend (e.g.
    # "ConceptDNA <noreply@yourdomain.com>") — Resend rejects sends from an
    # unverified domain, so this can't default to a guessed address.
    email_from_address: str = ""

    # A "running" job whose last_progress_at is older than this is presumed
    # dead (worker crashed/killed/redeployed) rather than genuinely still
    # working — app/core/jobs.py's reconcile_stale_jobs flips it to "paused"
    # instead of leaving it stuck forever. Generous on purpose: a slow
    # Gemini call on one item shouldn't false-positive as "stale" mid-run.
    stale_job_threshold_seconds: int = 300

    # LOCAL_EXTRACTION_PIPELINE.md Phase 14 — the DEFAULT engine a new
    # question-paper upload gets when the admin doesn't explicitly pick one
    # (per-job override: QuestionPaperIngestionJob.extraction_engine, set at
    # upload time — see app/admin/router.py's create_question_paper_ingestion
    # and the "Extraction Engine" selector on the upload form). Both engines
    # are permanent, real choices, not one replacing the other. "gemini"
    # (text-layer parsing + the ingestion quality gate in
    # pdf_ingest/vision_recovery.py) is the default per explicit user
    # direction on 2026-10-05, replacing the earlier "local" default: every
    # question the local engine produced was retired, and on this hardware
    # it ran out of memory or took tens of minutes per page.
    document_extraction_engine: str = "gemini"

    # Model chain for ingestion-time vision recovery of corrupted questions
    # (pdf_ingest/vision_recovery.py), routed model-first across every key
    # (gemini_router.generate_model_first). Strong models only — no lite
    # model: recovery reads equations, and flash-lite returning empty or
    # misread pages was the main cause of unrecovered questions. Recovery
    # only runs on pages that hold a corrupted question, so the cost is
    # small. Order from a live probe of every model on all 7 keys
    # (2026-10-06): 3.6-flash 7/7, 3.8-flash 5/7, 3.7-flash 6/7,
    # 3.5-flash 7/7 (the misses were transient 503s, not 404s).
    gemini_recovery_models: list[str] = [
        "gemini-3.6-flash",
        "gemini-3.8-flash",
        "gemini-3.7-flash",
        "gemini-3.5-flash",
    ]
    # Hard cap on API calls per recovered page, across all models and keys,
    # so one unreadable page can't burn through every key's quota — and a
    # per-model cap, so an overloaded model (live: 503 on every key at
    # once) can't use the whole budget before the next model is tried.
    # 3 keys x 4 models = 12.
    vision_recovery_max_attempts: int = 12
    vision_recovery_keys_per_model: int = 3
    # Page render resolution for recovery reads. 300 recovered pages that
    # failed repeatedly at the default 200 (measured on real stuck pages).
    vision_recovery_dpi: int = 300

    # All local-extraction devices default to CPU — this project's dev
    # machine has no CUDA GPU (12GB RAM, AMD integrated graphics per the
    # spec), and CPU must work as the default in every environment.
    ocr_device: str = "cpu"
    formula_device: str = "cpu"
    layout_device: str = "cpu"

    # No machine-specific hardcoded path — models download once here and
    # every worker process reuses the same cache.
    paddle_model_dir: str = "./.paddle_models"

    pdf_render_dpi: int = 250
    extraction_max_workers: int = 1
    # Real, measured on this project's dev machine (12GB RAM, CPU-only,
    # oneDNN disabled — see docs/EXTRACTION_BUILD_LOG.md Phase 4): OCR alone
    # took ~225s for a dense, two-column exam page (172 text lines). The
    # spec's own suggested default (120s) is provably too low; this leaves
    # headroom for layout+formula+table stages still to come.
    extraction_page_timeout_seconds: int = 600
    ocr_min_confidence: float = 0.60
    formula_min_confidence: float = 0.55
    classification_min_confidence: float = 0.65
    extraction_review_threshold: float = 0.75
    ml_model_dir: str = "./.ml_models"
    ml_min_training_samples: int = 200

    def effective_gemini_api_keys(self) -> list[str]:
        """The actual key pool to use: gemini_api_keys when set (rotation
        pool), otherwise a single-element list from gemini_api_key
        (backward compatible — an existing deployment with only the old
        single-key setting keeps working with no changes), otherwise empty
        (caller's own "missing required setting" check fires)."""
        if self.gemini_api_keys:
            return self.gemini_api_keys
        if self.gemini_api_key:
            return [self.gemini_api_key]
        return []

    def require(self, *names: str) -> None:
        """Fail loudly and specifically when a pipeline call needs config
        that was left blank, instead of surfacing an opaque SDK error."""
        missing = [n for n in names if not getattr(self, n, "")]
        if missing:
            raise RuntimeError(f"Missing required settings: {', '.join(missing)}")


@lru_cache
def get_settings() -> Settings:
    return Settings()
