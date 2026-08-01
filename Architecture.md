# ConceptDNA — Architecture

## Stack

- **Frontend:** Next.js (App Router) + React + TypeScript + Tailwind
- **Mobile:** React Native — built after the web MVP is stable (parity-follows-web, not a parallel build; see `Phases.md`)
- **Backend:** Python + FastAPI
- **Database:** PostgreSQL via Supabase
- **Auth:** SUPABASE AUTH
- **AI:** OpenAI, multimodal. Current flagship family as of mid-2026 is GPT-5.6 (Sol/Terra/Luna tiers) — use a mid-tier model for high-volume question extraction and reserve the top tier for harder classification/reasoning calls (difficulty prediction, Learning DNA inference). Re-confirm the exact model at implementation time; this space moves every few months, so specify capability (multimodal, structured JSON output, cost ceiling per question) rather than hard-pinning a version.
  **Interim (see Memory.md): running on Gemini, not OpenAI, until OpenAI credentials arrive.**
- **Vector search:** pgvector
- **Object storage:** Cloudflare R2 (page images, question-image crops).
  **Interim (see Memory.md): running on Supabase Storage, not R2, until R2 credentials arrive.**
- **Cache:** Redis
- **Background workers:** Celery
- **Deployment:** Docker

## Repo structure

```
conceptdna/
├── PRD.md
├── Architecture.md
├── Rules.md
├── Phases.md
├── Design.md
├── Memory.md                    # not created yet — added once coding starts
├── apps/
│   ├── web/                     # Next.js frontend
│   ├── mobile/                  # React Native — Phase 8+
│   └── api/                     # FastAPI backend
│       ├── app/
│       │   ├── auth/
│       │   ├── students/
│       │   ├── admin/
│       │   ├── questions/
│       │   ├── tests/
│       │   ├── ai_pipeline/     # extraction + classification
│       │   ├── learning_dna/
│       │   ├── recovery_engine/
│       │   ├── air_prediction/
│       │   └── core/            # config, db session, shared deps
│       └── workers/             # Celery tasks: extraction jobs, scoring jobs
├── packages/
│   └── shared-types/            # types shared web/mobile, mirrored to Pydantic schemas
├── infra/
│   ├── docker/
│   └── migrations/              # Alembic
└── docs/                        # fuller enterprise-grade spec set, if/when built
```

## Data flow — Admin ingestion pipeline (the load-bearing one)

1. Admin uploads PDF → stored in R2, job queued in Celery.
2. Worker renders each page to an image.
3. **Vision-first extraction**: each detected question region is sent to a multimodal model, which returns structured JSON (`question_type`, text, `options[]`, image references). The PDF's raw text layer is used only as a secondary cross-check/dedup signal — never as the primary source of question content.
4. Classification pass: subject / chapter / topic / difficulty — cross-checked against any "topics covered" table declared in the source PDF when present, since that's a high-confidence signal but not guaranteed on every paper.
5. Every extracted question gets a confidence score and is routed into a **confidence-gated review queue** — not a flat "review everything equally" list.
6. Admin approves or edits in the review UI. On approve, the question **and its original source page-image crop** are both persisted — never discard the image.
7. Publish → available to the test-generation service.

## Data flow — Student test-taking

Test start → questions served from the Question Bank (targeted by Learning DNA where applicable) → attempt events streamed to the tests service → on submit: scoring job → Learning DNA update job → Performance Analysis job → (Mock Tests only) AIR Prediction job.

## Question / option schema — polymorphic, locked in

`question_type`: `single_correct | assertion_reason | statement_pair | match_following | multi_statement_count | multi_part_numerical | image_dependent`
`option.type`: `text | image | latex`
Every question persists a reference to its source page-image crop, regardless of type — needed for re-processing and audit.

## Why vision-first, specifically

Plain PDF-text extraction on a real sample paper produced: word-spacing collapse on long questions, scrambled math (fractions/exponents/roots), broken reading order on the two-column layout, and destroyed structure on "Match the following" tables. A text-first pipeline produces confident-looking wrong data — worse than a visible failure for a product whose entire value is a trustworthy question bank.

## Deployment

Docker Compose locally (web, api, worker, redis). Postgres/Supabase and R2 are managed services, not containerized. Single-region for MVP — no multi-region requirement yet.
