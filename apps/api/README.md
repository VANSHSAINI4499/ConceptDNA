# ConceptDNA API

FastAPI backend. See `../../Architecture.md` for the stack and `../../Phases.md`
for what's in scope right now.

## Setup

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
cp .env.example .env      # then fill it in
```

## Run

```bash
# API
.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000

# Celery worker (needs CELERY_BROKER_URL)
.venv/Scripts/python -m celery -A workers.celery_app.celery_app worker \
  --loglevel=info --concurrency=1 --pool=solo \
  --without-gossip --without-mingle --without-heartbeat
```

`--pool=solo` is required on Windows; use the default pool on Linux/Docker.

The `--without-*` flags are not optional on metered Redis (Upstash bills per
command, and gossip/mingle/heartbeat chatter at the broker even when the worker
is completely idle). Stop the worker when you aren't using it.

## Migrations

Every schema change goes through Alembic — no exceptions (`../../Rules.md`).

```bash
.venv/Scripts/python -m alembic upgrade head
.venv/Scripts/python -m alembic revision -m "description"
```

## Provisioning an Admin

Admin is deliberately not self-serve. This is the only way to create one:

```bash
.venv/Scripts/python -m scripts.create_admin \
  --email you@example.com --password '...' --full-name "Your Name"
```

## Testing the ingestion pipeline without spending money

`scripts/dryrun_pipeline.py` runs the whole pipeline against the real sample
PDF with R2 and the OpenAI call stubbed out — real rendering, real confidence
scoring, real DB writes, no paid API calls. It cleans up after itself.

```bash
.venv/Scripts/python -m scripts.dryrun_pipeline          # verify and clean up
.venv/Scripts/python -m scripts.dryrun_pipeline --keep   # leave records behind
```

Keep this working. It's the only way to exercise the pipeline without a bill.

## Notes

- Auth tokens are verified against Supabase's JWKS endpoint (asymmetric keys).
  There is no shared HS256 secret — don't reintroduce one.
- A role is always read from the `profiles` table, never from a JWT claim.
- Extraction never marks an option correct: question papers carry no answer key.
