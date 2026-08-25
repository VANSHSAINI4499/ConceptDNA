# ConceptDNA — Project Context & Working Agreement

> If a `CLAUDE.md` already exists in this repo (with your PRD/Architecture/Rules/Phases/Design docs),
> merge the sections below into it rather than replacing it. This file is meant to sit alongside
> `PRD.md`, `Architecture.md`, `Rules.md`, `Phases.md`, and `Design.md`.

## What this project is
ConceptDNA is an AI-powered adaptive NEET (medical entrance exam) prep platform: a marketing
website plus a student platform (demo test → paid dashboard → adaptive testing → performance
analytics).

## Core User Journey (source of truth — do not deviate without asking)
Homepage → Demo Test → Enter Name → Attempt Test → Result → Choose/Purchase Plan → Payment →
Payment Successful → Automatic Enrollment → Confirmation Email → Student Account Activated →
Login → Student Dashboard → Attempt Tests → Submit Test → Individual Performance Report →
Download PDF → Test History

## Golden Rule — One Milestone at a Time
Never implement more than one phase per pass. After finishing a phase, report:
1. Exactly what changed
2. Every file changed
3. Any DB/schema changes (and migration impact)
4. Any new/changed APIs
5. Any new environment variables
6. Exact manual test steps + expected results
7. Known limitations
8. Close with: **"Phase X is ready for manual verification. I will not proceed to Phase X+1
   until you confirm."** — then STOP.

Never claim something works without actually running build/typecheck/lint/existing tests.

## Priority Order
- **P0 — Core user journey**: homepage → demo → payment → enrollment → dashboard → test →
  performance → PDF
- **P1 — Reliability**: backend payment validation, access expiry, server-synced timer, result
  persistence, authorization, error handling
- **P2 — Future architecture only** (never delays P0/P1): Personalized Mentor, Study Material,
  15-day Main Test, Advanced AI Analysis, Webcam Proctoring, Advanced Anti-Cheating

## Non-Negotiable Rules
- **Audit before coding.** Don't assume a technology/service exists just because requirements
  mention it — verify the real implementation first.
- **Don't guess.** If anything is unclear — payment provider, DB structure, env vars, auth flow,
  conflicting existing logic, missing API/route, email provider, deployment config — STOP and
  ask. Never invent credentials, URLs, API keys, DB tables, webhooks, or env vars. Never print or
  expose secrets.
- **Security.** Never trust the frontend for payment status, user role, subscription status, test
  completion, score, or timer expiration. All of these are validated server-side. A user must not
  be able to get paid access by editing browser state or API requests.
- **Database safety.** Before any schema change: explain the existing schema, the proposed
  change, migration impact, and confirm existing student/test/payment data stays safe. Prefer
  additive migrations. Never casually delete production/user data.
- **Backward compatibility.** Existing functionality keeps working unless requirements explicitly
  say to remove it. Before closing a phase, verify unrelated functionality hasn't broken.
- **No over-engineering.** Reuse existing architecture, don't introduce new frameworks without
  justification, don't rewrite working modules unnecessarily, no unneeded microservices, don't
  build P2 features early, don't refactor unrelated code.
- **Idempotency.** Payment webhooks can retry — never produce duplicate enrollment or duplicate
  emails.

## Definition of Done (per phase)
Not done because the UI looks right. Done only when: implementation is complete, backend logic is
correct, DB changes are correct, APIs work, errors are handled, manual test instructions are
provided, edge cases are considered, build/typecheck/lint/tests pass where applicable — **and**
Vansh has manually verified it.

## Required Testing Categories (every phase)
- **A. Happy path** — normal expected behavior
- **B. Edge cases** — refresh, duplicate submission, expired/failed payment, empty name, network
  failure, invalid route, multiple tabs, etc.
- **C. Security/authorization** — try accessing protected resources directly without the required
  state

## How We Work
Phase-by-phase prompts live in `Phase-Prompts.md`. Work them in order starting with Phase 0
(audit — no feature code). Don't skip ahead. Wait for an explicit "START PHASE N" message before
implementing that phase.

## Tech Stack
Confirm this against the real repo during the Phase 0 audit — don't assume it's still accurate:
Next.js / React / TypeScript / Tailwind CSS (web), FastAPI (backend), PostgreSQL via Supabase,
React Native (mobile, later). Monorepo layout: `apps/web`, `apps/api`, `apps/mobile`,
`packages/shared-types`, `infra/docker`, `infra/migrations`.
