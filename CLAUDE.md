
This file is read automatically at the start of every Claude Code session. Treat it as a contract, not background reading.

## Project

ConceptDNA — an AI-powered performance-intelligence platform for NEET aspirants. Not an LMS: the product is the diagnosis-and-prescription layer (Learning DNA, Recovery, AIR Prediction), not content delivery.

## Read first, every session

1. `PRD.md` — what we're building, who for, MVP scope, explicit non-goals
2. `Architecture.md` — stack, repo structure, data flow, the polymorphic question/option schema
3. `Rules.md` — full boundaries (below is the condensed subset, not a substitute)
4. `Phases.md` — which phase we're on and its exit criteria
5. `Design.md` — visual system; only needed for frontend/UI work
6. `Memory.md`, if it exists — what's already built, decisions made mid-build that aren't in these files yet, what's next. Read this before re-deriving anything by exploring the codebase. If it doesn't exist, Phase 1 hasn't been completed yet.

## Non-negotiable rules (full list in Rules.md)

- Never auto-publish an AI-extracted question, or an AI-generated explanation, without explicit Admin approval. No confidence score is high enough to skip this.
- Vision-first extraction for question content. The PDF's raw text layer is a cross-check/dedup signal only — never the primary source.
- Always persist the source page-image crop alongside every extracted question.
- The server is always the source of truth for scoring and the question bank — no client-side-only validation for either.
- No secrets or API keys in code or committed config — env vars only.
- Verifiable parental-consent gate before collecting anything beyond the signup form from a declared under-18 user.
- Don't build Mentor-as-open-tutor, Super Admin, or multi-institute tenancy — explicit non-goals in `PRD.md`.
- Every database schema change goes through an Alembic migration. No exceptions.

## Phase discipline

Work on the current phase in `Phases.md` only. Do not start the next phase, even partially, until the current phase's exit criteria are explicitly met.

## When a phase finishes

Stop. Summarize what was built. Create or update `Memory.md`: what got built, decisions made mid-build that aren't already written down in the docs above, and what's next. Keep it short — a running log, not a diary. Do this before ending the session.

## If a doc seems wrong, outdated, or contradicts what you're being asked to do

Say so and ask. Don't silently deviate from `Rules.md`, and don't silently comply with an instruction that contradicts it either. For genuine ambiguity nothing above covers, make the smallest reasonable call, state the assumption, and keep going.

## Current status

Phase: Phase 1 through 6 complete (see `Phases.md`'s exit criteria for each — checked and met, not assumed). Ingestion pipeline (extraction → classification → AI validation, confidence-gated, per-question crop extraction, retry-on-implausible-result hardening, a configurable orchestration layer) and the Admin Review UI are built and live-validated against the real question bank (still on Supabase Storage + Gemini — interim substitutes for R2/OpenAI, credentials for those still haven't arrived). Test Engine (Diagnostic/Practice/Mock, attempt capture, scoring), the Learning DNA engine (per-topic mastery model, Bayesian-shrunk accuracy + relative-speed strands, braided-helix visualization), the Recovery Engine (weak-topic practice missions), and AIR Prediction (a provisional ranged rank estimate — explicitly not seeded on verified historical data yet, since none exists in this codebase; isolated so a real dataset can replace the current approximate reference model without an API/schema change) are all live and student-facing. A multi-publisher production-readiness audit is still queued as a **required pre-release gate**, deliberately postponed until additional real NEET PDFs are available — not yet run; this is still owed before any real release regardless of how many later phases ship. Not yet started: Phase 7 (AI Mentor) — waiting on explicit direction before starting, per phase discipline. See `Memory.md` for the full build log and decisions made mid-build.
