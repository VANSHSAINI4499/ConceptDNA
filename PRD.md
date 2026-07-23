# ConceptDNA — Product Requirements Document

## What this is

An AI-powered performance-intelligence platform for NEET aspirants. It diagnoses what a student actually knows, builds a per-student **Learning DNA** profile, and prescribes what to practice or revise next. It is not a lecture-delivery LMS — the test content is the input, not the product.

## Who it's for

- **Student** (primary user) — a NEET dropper/repeat aspirant, typically 17–20, using the platform daily/weekly across a multi-month prep cycle. High test anxiety, time-constrained, motivated by rank, not grades.
- **Admin** — internal/institute staff who upload question papers, review AI-extracted questions, and publish to the question bank. Not a public/self-serve role for MVP.

No Mentor role, no Super Admin, no multi-institute tenancy in MVP — this is a deliberate scope line, not an oversight (see `Architecture.md` for why it keeps the data model simple).

## Core loop — Student

Signup (incl. parental consent if under 18) → Diagnostic Test → Learning DNA generated → Practice Tests (adaptive, drawn from DNA gaps) → Monthly Mock Tests (full-length, real exam conditions) → AI Performance Analysis → AIR Prediction → Recovery Plan → Adaptive Revision → repeat.

## Core loop — Admin

Upload Question Paper PDF → AI extracts every question (vision-first — see `Architecture.md`) → AI classifies subject/chapter/topic/difficulty/type → confidence-gated review queue → Admin approves/edits → Publish to Question Bank → available for test generation.

## MVP modules (reconciled against the SRS module list)

1. **Auth** — Supabase, Student/Admin roles only
2. **Student Dashboard**
3. **Diagnostic Test** engine
4. **Practice Test** engine (adaptive)
5. **Mock Test** engine — fixed format, mirrors the real exam: 180 Q / 720 marks / +4,−1 marking, 45 per subject
6. **Learning DNA Engine** — per-topic mastery model, updates after every scored attempt
7. **AI Performance Analysis** — post-test breakdown: accuracy, time-per-question, topic-level weakness
8. **AI Recovery Engine** — targeted practice missions generated from weak topics
9. **AIR Prediction** — seeded on public historical marks-to-rank data before relying on proprietary user data (see `Architecture.md`, cold-start note)
10. **AI Mentor** — *scoped small for MVP*: answers grounded only in the student's own DNA/performance data ("why is my Physics rank lower than Chem?"). **Decision:** open-ended tutoring/doubt-solving is out of scope for v1 — revisit post-launch.
11. **Question Intelligence Engine** — **this is the AI extraction/classification pipeline itself**, not a separate user-facing module. It lives entirely inside the Admin ingestion flow.
12. **Admin Dashboard** — upload, review queue, publish, question bank browser

## Explicit non-goals for MVP

- No human mentor/tutor marketplace
- No Super Admin / multi-institute licensing (single content-owner assumption — revisit if the business model changes)
- No offline mode
- No payments/subscriptions in v1
- No open-ended AI tutoring or doubt-solving chat

## Acceptance criteria that are non-negotiable

- A question is **never** shown to a Student until an Admin has explicitly approved it — no auto-publish path, at any confidence score.
- Every Mock Test is generated respecting real NEET structure (45 Q × 4 subjects, 720 max marks, +4/−1) unless explicitly configured otherwise.
- A Student's Learning DNA updates **only** from scored, submitted attempts — never from an in-progress or abandoned test.
- AIR Prediction always shows a confidence range, never a bare single number, until the model has enough live data to justify a point estimate.
- Signup for a declared age under 18 blocks on verifiable parental consent before any data beyond the signup form is collected.

## Early success signals

- Diagnostic → first Practice Test completion rate
- Median Admin review time per uploaded paper (proxy for extraction quality)
- % of extracted questions requiring manual correction (should trend down as the pipeline improves)
