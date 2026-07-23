# ConceptDNA — Build Log

Running log of what's built and decisions made mid-build that aren't in `PRD.md` / `Architecture.md` / `Rules.md` / `Phases.md` / `Design.md`. Short entries only.

---

## Phase 1 — Foundations ✅ complete (2026-07-23)

**Built**
- Monorepo per `Architecture.md`: npm workspaces at root, `apps/web` (Next.js 16 + TS + Tailwind 4), `apps/api` (FastAPI), `packages/shared-types`, `infra/migrations`. `apps/mobile` deliberately skipped (Phase 8).
- Supabase Auth, Student/Admin roles. Pages: `/`, `/login`, `/signup`, `/dashboard`.
- Alembic migration `0001` applied to the live Supabase DB: `profiles`, `consent_records`, `questions`, `options`, `tests`, `test_questions`, `attempts`, `attempt_answers` + 8 enums.
- Parental-consent gate stubbed: under-18 signup writes a `consent_records` row with `status=pending`. **No verification mechanism chosen yet — that's still an open decision.**

**Decisions made during the build (not in the docs)**

1. **Supabase uses asymmetric JWT signing keys** on this project (keys are `sb_publishable_…` / `sb_secret_…`, tokens are ES256). The API verifies via the project's JWKS endpoint — there is **no** `SUPABASE_JWT_SECRET` and no HS256 shared secret. Don't reintroduce one.
2. **`leeway=30` on `jwt.decode`** — without it, tokens failed with `ImmatureSignatureError: token is not yet valid (iat)` due to clock skew between this machine and Supabase's auth server. This was a real, reproducible failure, not theoretical.
3. **Email confirmation is ON** in this Supabase project, so `signUp` returns no session and the profile can't be created at signup time. Flow instead: signup stashes `full_name` + `date_of_birth` in Supabase `user_metadata` → on first login the dashboard sees `/auth/me` 404 and calls `/auth/complete-signup` from that metadata. `get_or_create_profile` is idempotent (verified: no duplicate consent row on repeat calls).
4. **Role is always read from `profiles`, never from a JWT claim** — a client editing a claim must not be able to self-elevate to Admin.
5. **Admin is not self-serve.** Only `apps/api/scripts/create_admin.py` creates one. It recovers from a partial prior run (auth user created but profile insert failed) instead of erroring.
6. **`AuthUser` stub model** (`app/auth/models.py`) maps Supabase's managed `auth.users` purely so SQLAlchemy can resolve the cross-schema FK from `profiles.id`. Migrations must never create or alter it — keep `schema="auth"` excluded from autogenerate.
7. **`profiles.date_of_birth` / `is_minor` are nullable** — they're Student-only. Admin accounts leave them null rather than carrying a fabricated DOB.
8. **`questions.metadata` column is mapped to the Python attribute `extra`** — `metadata` is reserved on SQLAlchemy declarative classes. Column name in SQL is still `metadata`.
9. **Next.js 16 renamed the `middleware` file convention to `proxy`** — auth route-guarding lives in `apps/web/src/proxy.ts`.
10. **Alembic `env.py` escapes `%` → `%%`** before handing the DB URL to configparser, or a URL-encoded password breaks interpolation.

**Env / setup notes**
- `apps/api/.env` and `apps/web/.env.local` hold real credentials and are gitignored. `.env.example` / `.env.local.example` document the required keys.
- The Supabase database password was reset during setup; the original one in the dashboard connection string no longer works.
- Test accounts exist: `admin.test@conceptdna.internal` (Admin) and `manjusaini8273@gmail.com` (Student, DOB 2010-05-15 → minor, consent pending). Passwords are not recorded here.

**Verified**
- Admin register + login → dashboard, confirmed in-browser.
- Student login → `/auth/me` 404 → `complete-signup` → `role=student`, `is_minor=true`, `consent_status=pending`; repeat call is idempotent. Confirmed against the live API.
- `questions` table exists and is empty (0 rows).
- `npm run build` and `tsc --noEmit` both clean.

**Known gap:** the Student dashboard's *rendered* consent banner was never re-checked in the browser after the clock-skew fix (the auth chain underneath it is verified at the API level). Worth an eyeball on the next frontend pass.

---

## Phase 2 — Admin ingestion pipeline 🚧 in progress

**Built (all code paths done; only the two live external calls are unexercised)**
- Migration `0002`: `uploads`, `extraction_jobs` + provenance columns on `questions` (`upload_id`, `source_page_number`, `source_question_number`, `extraction_model`). Applied to the live DB.
- `app/ai_pipeline/`: `renderer` (PDF→PNG via PyMuPDF), `schemas` (structured-output contract), `prompts`, `extractor` (vision call), `confidence` (scoring).
- `app/core/storage.py`: R2 client (S3-compatible, boto3) + key layout.
- `workers/`: Celery app + `extract_upload` task.
- `app/admin/router.py`: `POST/GET /admin/uploads`, `GET /admin/uploads/{id}`, `GET /admin/jobs/failed`.
- `infra/docker/`: compose + Dockerfile for api/worker/redis.
- `scripts/dryrun_pipeline.py`: runs the whole pipeline with R2 and OpenAI stubbed. Keep this working — it's the only way to test the pipeline without spending money.

**Findings from the real sample paper (these drove real decisions)**
1. **The text layer is unusable, confirmed empirically.** On p2 the word "by" splits into `b`+`y`; Q3's options extract as `(1) 2 m s` `−` `3 m s−` `(2)` `(4)` `(3)` — detached from their values *and out of order*; `√` in `v=√x` silently vanishes; question numbers 1–10 are dumped up front, severed from their bodies. The rendered image at 200 DPI has none of these problems. Vision-first is not a preference here, it's the only correct option.
2. **200 DPI, not 150.** Verified legible incl. `m s⁻²` superscripts. Render cost is negligible (18 pages in 1.3s), so there's no reason to economise here.
3. **The collapsed word-spacing defect is baked into the PDF's glyph positioning** (e.g. Q9 `Anopenliftiscomingdownfromthetopofa`) — it shows up in the *rendered image* too, not just the text layer. The model must segment it. Handled: prompt calls it out explicitly, and `confidence.py` caps such questions at 0.7 → priority review.
4. **⚠️ The sample paper contains NO answer key.** It ends at Q180 with no key section. So extraction *cannot* populate `options.is_correct`, and inferring it with a model is unacceptable for a medical entrance exam. **Decision:** extraction always writes `is_correct=False`; the correct option is designated by an Admin during review. **This makes an unresolved Phase 3 requirement: approval must refuse to publish a question with no correct option marked, or scoring silently breaks in Phase 4.** Needs deciding: manual entry in the review UI, or a separate answer-key upload matched by question number.

**Confidence design:** the model's self-reported score is combined with deterministic structural checks and the *lower* wins — a model can be confidently wrong. `match_following`, `image_dependent`, `multi_part_numerical`, image options, figures and collapsed spacing are all capped below the 0.85 priority-review threshold regardless of what the model claims. Low confidence never drops or hides a question (Rules.md), only reorders the queue.

**Verified**
- Dry run over the real 18-page paper: job `succeeded`, 18/18 pages rendered and stored, questions persisted `pending_review` with source crops, **zero options marked correct**, confidence gate correctly split fast-track (0.98) from priority (0.75, 0.70).
- Failure path: a mid-run exception leaves `job.status=failed` with `error_message`, preserves partial progress (`pages_done=2/18`), and surfaces via `GET /admin/jobs/failed`.

**Broker: Upstash Redis — wired and verified (2026-07-23)**
- The user supplied Upstash **REST** credentials (`UPSTASH_REDIS_REST_URL`/`_TOKEN`). Celery cannot use the REST API — it needs the Redis wire protocol. **The REST token does work as the Redis TCP password**, so the working URL is `rediss://default:<REST_TOKEN>@popular-pigeon-171900.upstash.io:6379?ssl_cert_reqs=required`. `ssl_cert_reqs` is mandatory for `rediss://` in Celery.
- Verified: broker connects, worker consumes, `workers.tasks.health_check` round-trips to `SUCCESS`.
- **Upstash bills per command and an idle Celery worker is chatty.** Config now sets `worker_send_task_events=False` and `result_expires=3600`; the worker must run with `--without-gossip --without-mingle --without-heartbeat` (baked into docker-compose and the README). **Stop the worker when not in use.** Upstash proxies Redis and does not expose `INFO commandstats`, so usage can't be measured from code — check the Upstash console.
- `visibility_timeout` is set to 3600 and must stay above `task_time_limit`, or a still-running extraction gets redelivered and the paper is processed (and billed) twice.
- Windows needs `--pool=solo`; the default pool is fine in Docker.

**Still needed to finish Phase 2**
- Cloudflare R2 credentials.
- OpenAI API key — **and confirm the model names in `.env.example` actually exist**; they're placeholders from `Architecture.md`, not verified.
- Then: run a real extraction over the sample paper and check accuracy against the rendered pages. The classification pass (subject/chapter/topic/difficulty) is prompted but not yet wired into the task.
