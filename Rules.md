# ConceptDNA — Rules for AI-Assisted Development

These are boundaries, not suggestions. If a rule here would block something that seems necessary, stop and flag it rather than working around it.

## Use
- FastAPI + Pydantic v2 for every API schema — no ad hoc dict responses.
- SQLAlchemy 2.0 style + Alembic for every schema change — no schema edits without a migration.
- Next.js App Router (not the Pages Router).
- Tailwind for all styling — no separate CSS files unless Tailwind genuinely can't express something.
- Zod (or equivalent) for frontend runtime validation of anything coming back from the API.
- Celery for anything not fast enough for a synchronous request — extraction jobs, scoring, Learning DNA recomputation.

## Avoid
- No new backend framework or ORM without updating this file and `Architecture.md` first.
- No client-side-only validation for anything touching scoring or the question bank — the server is always the source of truth.
- No secrets or API keys in code or committed config — env vars only (`.env.example` documents what's required, never real values).
- No synchronous OpenAI calls inside a request/response cycle for extraction work — always queue it.

## AI pipeline rules (non-negotiable — see `Architecture.md` for the reasoning)
- Never auto-publish an AI-extracted or AI-edited question without explicit Admin approval. No confidence score is high enough to skip this.
- Never auto-publish an AI-generated explanation without human verification — a wrong explanation teaches a wrong concept in a high-stakes exam context, a different order of mistake than a wrong metadata tag.
- Always persist the source page-image crop alongside the structured extraction. Re-processing needs the image, not a re-guess at possibly-mangled text.
- Vision-first, not text-first, for question *content* extraction. The PDF's raw text layer is a cross-check/dedup signal only.
- Every extraction carries a confidence score. Never silently drop or hide low-confidence extractions — surface them, flagged, in the review queue.

## Error handling
- API errors return a consistent shape: `code`, `message`, and `field` when applicable. No bare 500s or stack traces reaching the client.
- Any Celery task failure must be visible to Admin (a failed-jobs view), not just logged and silently dropped.
- Never fail an entire test submission because one downstream job (e.g. the Learning DNA update) errors. Score the test; queue a retry for the rest.

## Data protection
- Verifiable parental consent is required before collecting anything beyond the signup form from any user who declares an age under 18. India's DPDP framework requires this, with full operational compliance due by 13 May 2027 — build it in now, don't retrofit it later.
- No third-party analytics or tracking script may receive student PII without an explicit consent gate.

## Scope discipline
- Don't build Mentor-as-open-tutor, Super Admin, or multi-institute tenancy "just in case." These are explicit non-goals in `PRD.md`. Building them speculatively adds real schema and permission debt for no MVP benefit.
- Don't start work from a later phase in `Phases.md` while the current phase's exit criteria aren't met yet.
