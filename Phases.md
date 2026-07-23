# ConceptDNA — Build Phases

Build one phase at a time. Don't start Phase N+1 while Phase N's exit criteria aren't met — that's the entire point of this file existing.

### Phase 1 — Foundations

- Repo scaffolding per `Architecture.md`
- Auth (SUPABASE), Student/Admin roles, signup incl. parental-consent gate for declared under-18 users
- Core DB schema + migrations: users, questions (polymorphic schema), tests, attempts
- **Exit criteria:** an Admin and a Student can both register and log in; an empty question bank exists in the DB.

### Phase 2 — Admin ingestion pipeline

- PDF upload → R2 storage → Celery job → vision-first extraction → classification → confidence scoring
- **Exit criteria:** uploading a real sample NEET paper produces a set of structured, confidence-scored question records sitting in a review queue (not yet published).

### Phase 3 — Admin review & publish

- Review queue UI (confidence-sorted), edit/approve/reject actions, publish-to-bank
- **Exit criteria:** an Admin can take Phase 2's output and produce a clean, published question bank from it.

### Phase 4 — Test engine

- Diagnostic Test, Practice Test, Mock Test generation (Mock respects real NEET structure)
- Attempt capture: per-question timing, answer, correctness
- **Exit criteria:** a Student can take a full Diagnostic Test end-to-end and see a raw score.

### Phase 5 — Performance intelligence

- Learning DNA engine (per-topic mastery model)
- AI Performance Analysis (post-test breakdown)
- **Exit criteria:** after a test, a Student sees a topic-level breakdown, not just a score.

### Phase 6 — Recovery & prediction

- Recovery Engine (targeted practice from weak topics)
- AIR Prediction, seeded on public historical data first (see `Architecture.md`)
- **Exit criteria:** a Student gets a concrete "practice this next" recommendation and a ranged rank estimate.

### Phase 7 — AI Mentor (scoped)

- Guided Q&A grounded only in the student's own DNA/performance data
- **Exit criteria:** a Student can ask "why" questions about their own results and get grounded, not open-ended, answers.

### Phase 8 — Mobile

- React Native parity build of Student-facing flows only (Admin stays web-only for MVP)
- **Exit criteria:** the core Student loop — test-taking, dashboard, recovery — works on mobile.

### Phase 9 — Hardening

- Load testing, AI-API cost modeling at scale, monitoring/alerting, backup and disaster recovery
- **Exit criteria:** ready for a real cohort of students, not just a demo.

---

**When a phase finishes:** update (or create, if this is Phase 1) `Memory.md` with what got built, key decisions made mid-build that aren't in these files yet, and what's next — before starting the next phase or the next chat session.
