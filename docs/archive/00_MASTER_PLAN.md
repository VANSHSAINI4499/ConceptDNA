# ConceptDNA — Master Development Plan & Documentation Roadmap

**Status:** Planning complete — nothing below `00_MASTER_PLAN.md` has been built yet, on purpose.
**Inputs reviewed:** Original vision brief · SRS v2.0 draft · Sample question paper (MS‑02, 19‑Jul‑2026, "Dropper NEET," Code 826, 180 Qs)
**Rule this document follows:** no folder gets created until it can be filled with real, specific content — so folders `01`–`12` don't exist on disk yet. This file is the index that governs the order they'll appear in.

---

## 1. What This Project Actually Is (in one paragraph)

ConceptDNA is not a test-series app with analytics bolted on — the analytics **is** the product. A student's value from the platform comes entirely from the accuracy of two things: the metadata on every question in the bank, and the fidelity of the performance signal captured on every attempt. Everything downstream — Learning DNA, Recovery Plans, AIR Prediction — is a function computed on top of those two data sources. That's why the brief calls the AI PDF pipeline "one of the highest-priority modules" — it isn't a back-office utility, it's the foundation the entire student-facing product sits on. Two roles only (Student, Admin) is a real scope constraint, not a placeholder — it should keep auth and permissions simple, and I've held that line throughout this plan.

---

## 2. Reality Check: What the Sample Paper Actually Tells Us

This is the most important section in this document, because it changes concrete decisions in `06_AI_Architecture`, `04_Database`, and `02_PRD` — not just implementation details. The brief asked for the AI to extract Question Text, Options, Images, Subject, Chapter, Topic, Difficulty, Type, and Time Estimate from PDFs "similar to the attached NEET paper." I read that paper as an engineer would read a spec, not as a student would read an exam. Here's what it actually contains:

**Document profile:** 180 MCQs, 45 per subject (Physics / Chemistry / Botany / Zoology), strict two-column layout, standard NEET marking (4 / −1, 720 max), a "Topics Covered" table mapping each subject to its chapter(s) up front, and a running chapter-name header per page.

**Finding 1 — Plain text extraction will silently produce garbage for a meaningful slice of questions.**
A large fraction of the longer/wrapped questions lose *all* word spacing when pulled through standard text extraction — e.g. the lift-and-stone problem (Q9) or the rocket problem (Q19) come out as one unbroken string of characters. This isn't a rare edge case; it's common enough in this single paper that any pipeline relying on `pdftotext`/`pdfplumber`-style raw text as the source of truth will need a repair step just to make the text readable, and repair-by-heuristic on already-mangled text is unreliable for anything graded.

**Finding 2 — Math-heavy content doesn't survive text extraction at all.**
Questions with fractions, square roots, or stacked exponents (e.g. Q32's velocity-decay options, Q38's average-speed options) extract as disconnected tokens with no positional relationship to each other. There is no text-cleanup rule that reconstructs a fraction from scattered characters. This is a hard stop for any "extract text, then have an LLM clean it up" design for Physics/Chemistry numericals.

**Finding 3 — The two-column layout matters for reading order, not just formatting.**
Confirmed column-per-page splits (e.g. Qs 1–6 left / 7–10 right on one page). Any extraction that reads left-to-right across the full page width instead of column-then-column will interleave two unrelated questions.

**Finding 4 — "Match List-I with List-II" is a distinct, recurring question type (~5% of this paper) that cannot be modeled as "text + 4 options."** It showed up 9 times (Qs 42, 54, 62, 106, 135, 166, 173, 175, 180). It's a genuine table: two labelled columns of items (I–IV matched against A–D), and the question bank needs a structured type for this — not a shoehorned text blob — or the extraction will scramble the pairing exactly the way plain-text extraction already does in this sample.

**Finding 5 — Assertion–Reason and Statement-I/II questions are common (~15–20 of 180) and unusually well templatized.** They always resolve to the same four options ("A true, R false" / "A false, R true" / "both true, R explains A" / "both true, R doesn't explain A"). That's good news: this is the one question type where classification can be near-deterministic once the stem is correctly parsed, and it's worth its own `question_type` value so the UI/answer-key logic doesn't have to special-case it later.

**Finding 6 — Some answer *options* are images, not text.** Qs 8, 24, and 35 each present four small velocity/acceleration graphs as the four options — there's no text alternative to fall back on. The schema has to support `option.type = image` per option, not just per question. This one is easy to miss if the schema is designed only by reading the brief and not the sample.

**Finding 7 — Chemical formulas lose subscripts/superscripts in plain extraction** (e.g. CaOCl₂, K₂Cr₂O₇, Na₂S₂ all degrade to inconsistent spacing/loose digits). Chemistry-specific normalization or vision-based reading is needed; regex cleanup alone will misfire on ambiguous cases.

**Finding 8 — The reliable anchors are: sequential question numbers, a consistent `(1)(2)(3)(4)` option marker, and an upfront Topics-Covered table.** These are worth leaning on as high-confidence structural signals (they held up perfectly across all 180 questions in this sample) — but the topics table giving subject/chapter for free is a convention of *this* paper, not a guarantee for every paper an admin will upload, so subject/chapter detection still needs a real classifier as the general-case path, with the declared table used as a high-confidence override when present.

**The implication, stated plainly:** a pipeline that does *text extraction → LLM cleans it up* will produce a plausible-looking but factually wrong question bank for a meaningful percentage of entries — for a NEET prep product, a scrambled option order or a mis-copied number in a numerical question is worse than an admin catching an empty field, because it's a wrong answer key that looks correct. This pushes the whole pipeline design in `06_AI_Architecture` toward **vision-first extraction**: render each page (or each detected question region) as an image and have a multimodal model read it directly into structured JSON, using the text layer only as a secondary signal for de-duplication and search indexing — not as the primary source of question content. This is a specific, non-default architectural call and it's carried into Section 6 below.

---

## 3. Gap Analysis: SRS v2.0 Draft vs. What's Actually Needed

The draft is honest about its own state — it says outright it's a foundation that needs to expand to ~80–100 pages. Reading it against the vision brief, three concrete things need reconciling before `01_SRS` can be considered final, not just "more detail everywhere":

- **The AI pipeline described in the SRS draft is more complete than the one in the vision brief, and is the better baseline.** Brief: *Upload → Extract → Classify → Review → Approve → Publish*. SRS draft: *Upload → OCR → Extraction → Duplicate Detection → Subject → Chapter → Topic → Difficulty → Bloom → NCERT → Explanation Generation → Review → Publish*. I'm adopting the SRS draft's granularity as the real pipeline and layering the vision-first extraction call (Section 2) into its OCR/Extraction stages.
- **"AI Mentor" and "Question Intelligence Engine" appear as core modules in the SRS draft's module list but have no corresponding stage in either journey diagram.** Either they're sub-components of modules that already exist (Mentor as a chat surface over the Recovery/Analysis engines, Question Intelligence as the pipeline itself under a different name), or they're new scope that needs its own journey stage. This needs a decision before `02_PRD` can define screens for them — flagging it rather than guessing which.
- **There are no Non-Functional Requirements anywhere yet** — no latency/uptime targets, no concurrency targets, no explicit data-protection posture. Given the user base (NEET droppers are commonly 17–19, meaning a real fraction of registered Students will be minors), this isn't optional boilerplate: **India's DPDP Act 2023 and its 2025 Rules (notified Nov 2025) require verifiable parental consent for any user under 18, with full operational compliance mandatory by 13 May 2027.** That's inside this project's realistic build-and-launch window, so the Student signup flow, consent capture, and data-retention design need to account for a parental-consent path from `02_PRD` onward rather than being retrofitted later. (This is a compliance-relevant detail, not legal advice — worth a real legal review closer to launch.)
- **One scope question worth confirming rather than assuming:** the sample paper is branded "Dropper NEET," batch-coded "MS‑02," with its own question-code ("826") — that's the signature of a coaching institute's internal test-series format, not a generic public paper. If ConceptDNA is meant to serve one institute's own content pipeline (single-tenant Admin), the current 2-role model is exactly right. If it's meant to be licensed to *multiple* institutes later, "Admin" will eventually need an organization boundary even if that's out of scope for MVP. I'm building `01_SRS` on the single-tenant assumption per the brief's "no Super Admin" instruction — flagging it so it's a conscious choice, not a default.

---

## 4. Complete Folder Roadmap

| # | Folder | What actually goes in it | Depends on |
|---|--------|---------------------------|------------|
| 01 | `01_SRS` | Full FR/NFR, role-permission matrix, both journeys reconciled, the complete AI pipeline (Section 3), data-protection posture | This doc |
| 02 | `02_PRD` | Every screen incl. Admin review queue and Student consent/onboarding flows, every button state, acceptance criteria per flow | 01 |
| 03 | `03_Software_Architecture` | Service boundaries (monolith-first vs. microservices — see Section 6), request flow, Celery worker topology, deployment diagram | 01, 02 |
| 04 | `04_Database` | ER diagram, polymorphic question/option schema (Section 6), constraints, indexes, migration strategy for "future" fields (Bloom, NCERT) | 01, 03 |
| 05 | `05_API_Specification` | Every endpoint: method, request/response contracts, validation, auth, error codes — including the Admin review/approve endpoints | 03, 04 |
| 06 | `06_AI_Architecture` | Vision-first PDF pipeline, extraction confidence scoring, classification prompts, Learning DNA model, Recovery Engine, AIR Prediction (incl. cold-start plan), RAG/pgvector design | 04, plus Section 2 findings directly |
| 07 | `07_Backend` | FastAPI folder structure, module boundaries, Celery task layout — structure only, no business logic | 03, 05 |
| 08 | `08_Frontend` | Next.js app structure, routing, state management approach, shared component boundaries | 02, 03 |
| 09 | `09_Mobile` | React Native structure, what ships in v1 vs. defers to web-parity-later (Section 6) | 02, 08 |
| 10 | `10_UI_UX` | Screen inventory, navigation map, user flows, component library — with the Admin review UI designed for *speed* given Section 7's bottleneck risk | 02 |
| 11 | `11_DevOps` | Docker setup, CI/CD, env vars, deployment + scaling strategy, cost model for AI API usage at scale | 03, 07 |
| 12 | `12_Project_Management` | Milestones, sprint plan, task breakdown, timeline, full risk register (Section 7 is the seed) | Everything above |

---

## 5. Build Sequence

Documentation only, in this order — no code until it's done, per the brief:

1. **`01_SRS` + `02_PRD`** — the foundation. Nothing else can be written confidently until roles, flows, and screens are locked.
2. **`03_Software_Architecture` + `04_Database`** — architecture and schema together, since the polymorphic question model (Section 6) has to be right before either can be finished independently.
3. **`06_AI_Architecture`** — pulled forward out of numeric order, same logic the brief already applies ("the AI PDF pipeline is one of the highest-priority modules"). This is where Section 2's findings get turned into an actual pipeline spec.
4. **`05_API_Specification`** — once data model and AI contracts are both fixed, the API surface follows directly.
5. **`07_Backend` + `08_Frontend` + `09_Mobile`** — structural scaffolding docs, done together since they share boundaries.
6. **`10_UI_UX`** — screen-by-screen detail on top of the PRD's flows.
7. **`11_DevOps`** — deployment/scaling, now that services and workers are defined.
8. **`12_Project_Management`** — written last on purpose, because a roadmap written before the architecture exists is just guessing. Folds in every risk flagged along the way.

**Recommended implementation order once docs are signed off** (this answers the brief's closing ask directly):
Auth & user model → DB schema/migrations → Admin PDF upload + vision-first extraction pipeline → Admin review/approve/publish workflow → Question bank + test-generation engine → Student diagnostic test flow → Student practice/mock flow → Performance analytics engine → Learning DNA profile → Recovery Engine → AIR Prediction (seeded on public historical data first, per Section 6) → AI Mentor surface → React Native app → DevOps hardening/scaling for launch.
The ordering logic: nothing on the student side is trustworthy until the question bank and the scoring signal underneath it are trustworthy — so the entire admin content pipeline is built and stabilized *before* the first student-facing analytics feature, even though students are the primary user.

---

## 6. Architectural Decisions Already Locked In (with reasoning)

These get carried into the relevant folders rather than re-litigated there:

- **Vision-first extraction, text-layer as secondary signal.** Directly justified by Section 2 — text extraction alone produces confident-looking wrong answers, which is worse than a visible failure.
- **Polymorphic question schema.** `question_type` enum: `single_correct`, `assertion_reason`, `statement_pair`, `match_following`, `multi_statement_count`, `multi_part_numerical`, `image_dependent`. `option.type`: `text | image | latex`. This isn't over-engineering — six of these seven types are already present in one 180-question sample.
- **Store the original page-image crop alongside the structured extraction for every question**, not just the final text. When (not if) an admin flags a wrong extraction, re-processing needs the source image, not a second guess at what the mangled text meant.
- **Admin review is a confidence-gated queue, not a flat manual-review-everything step.** High-confidence extractions (clean single_correct MCQs, which are most of the paper) fast-track; low-confidence ones (match_following, image_dependent, anything the model flags uncertain) get priority human attention. Reviewing all 180 questions with equal scrutiny doesn't scale past a handful of uploads a week.
- **Reserve schema fields for Bloom Taxonomy and NCERT Mapping now, even though both are marked "future."** Adding a nullable column later is trivial; migrating a live question bank to add a required classification field later is not.
- **Explanation Generation (from the SRS draft's pipeline) is human-verified before publish, full stop.** This is the one AI pipeline stage I'd treat differently from the rest — a wrong extracted option is bad, but an AI-generated explanation that teaches a wrong physics concept to a student prepping for a high-stakes medical entrance exam is a different order of harm. No auto-publish path for generated explanations in MVP.
- **AIR Prediction cold-start plan:** don't wait for proprietary user data to exist before shipping a prediction feature. Seed the initial model on publicly available historical NEET marks-to-percentile/rank data (published each year), and treat the platform's own user data as a refinement layer that improves the model over time, not the only input.
- **Mobile scope: React Native ships as parity-follows-web, not a simultaneous parallel build.** Splitting engineering attention across two frontends before the core loop (diagnostic → DNA → practice → analysis) is proven on one platform is a real timeline risk for an MVP.
- **On the AI vendor stack:** the brief specifies OpenAI. As of this writing OpenAI's current flagship family is GPT‑5.6 (Sol/Terra/Luna tiers), with Terra positioned as the balanced-cost option — worth using a mid-tier multimodal model for high-volume question extraction and reserving the top tier for the harder classification/reasoning calls (difficulty prediction, Learning DNA inference). Model names and pricing in this space move roughly every few months, so `06_AI_Architecture` should specify capability requirements (multimodal, structured JSON output, cost ceiling per question) rather than hard-pinning a model version that will likely be superseded before you ship.

---

## 7. Risk Register (seed — full version lives in `12_Project_Management`)

| Risk | Why it matters | Early mitigation |
|---|---|---|
| AI API cost at scale | Every question, in every uploaded paper, potentially reprocessed on re-review, is a paid API call | Cost-model this explicitly in `11_DevOps`; use tiered models (Section 6) |
| Admin review bottleneck | If extraction confidence is often low, Admin becomes the pipeline's ceiling | Confidence-gated queue (Section 6); design review UI for batch speed in `10_UI_UX` |
| AIR Prediction cold start | No proprietary data on day one | Seed with public historical data (Section 6) |
| Explanation-generation accuracy | Wrong AI explanation teaches a wrong concept for a high-stakes exam | Mandatory human verification gate, no auto-publish |
| DPDP / minors' data | NEET droppers commonly include under-18 users; full compliance required by May 2027 | Build parental-consent path into onboarding from `02_PRD`, not after |
| Single-tenant vs. multi-institute ambiguity | Sample paper is institute-branded; brief says no Super Admin | Confirmed single-tenant assumption for MVP (Section 3) — revisit if licensing model changes |
| Mobile scope creep | React Native in parallel with web could stretch MVP timeline | Parity-follows-web sequencing (Section 6) |

---

## 8. Next Step

`01_SRS` is next: the full FR/NFR/role/journey/pipeline specification, built on this plan rather than the executive-summary draft — including the AI-Mentor/Question-Intelligence reconciliation and the NFR/compliance section flagged in Section 3. Say the word and I'll build it out in full; happy to adjust anything above first if any of the assumptions in Sections 3 or 6 don't match what you intended.
