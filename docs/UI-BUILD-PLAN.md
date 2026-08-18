# ConceptDNA — Reference UI Analysis & Build Plan

**Purpose of this file:** this is a working spec, not a pitch doc. It translates the ContentDNA/ConceptDNA reference UI mockups into a design-token set, a full screen inventory, one fully-specified example screen, and a 10-phase build sequence. It's meant to sit alongside `PRD.md`, `Architecture.md`, `Design.md`, and `Phases.md` in the repo root — treat it as the authoritative screen-to-phase mapping, and use `Design.md`/`Architecture.md` for anything it doesn't cover (data model detail, non-UI infra, etc).

Stack this plan assumes (already decided): Next.js + React + TypeScript + Tailwind (web), React Native (mobile), Python + FastAPI, PostgreSQL via Supabase + pgvector, Redis, Cloudflare R2, OpenAI API, Celery, Docker.

Current status: Phase 1 (foundations: auth, roles, core DB schema + migrations) is the active phase — everything below Phase 1 is not started.

---

## 1. Design Tokens

Pull these verbatim into `tailwind.config` / `Design.md` — they're read directly off the reference screens, not reinterpreted.

| Token | Value | Use |
|---|---|---|
| `--bg` | `#0A0E1F` | base app background (dark surfaces) |
| `--bg-elevated` | `#0E1330` | section backgrounds |
| `--bg-card` | `#121A3C` | card surfaces |
| `--border` | `rgba(255,255,255,0.08)` | default hairline border |
| `--blue` | `#3B82F6` | primary actions, links, active nav state |
| `--violet` | `#8B5CF6` | secondary accent, AI/insight surfaces |
| `--gradient` | `linear-gradient(135deg, #3B82F6, #8B5CF6)` | CTA buttons, banners, badges |
| `--green` | `#22C55E` | success, correct answers, "operational" status |
| `--amber` | `#F59E0B` | warnings, pending states |
| `--red` | `#EF4444` | errors, incorrect answers |
| `--text` | `#EEF1FB` | primary text on dark |
| `--text-muted` | `#93A0C4` | secondary text on dark |
| form surfaces | `#FFFFFF` | onboarding/auth forms sit on white cards, not dark |

Typography: Inter for both display and body (weights 400–800). Monospace (JetBrains Mono or similar) for numeric/data displays (scores, timers). Border radius: 10–16px for cards, full pill for badges/buttons.

---

## 2. Surfaces Overview

| Surface | Screens | Auth state |
|---|---|---|
| Marketing site | 7 | public |
| Onboarding & billing | 6 | unauthenticated → paid |
| Student app | 14 | authenticated student |
| Admin panel | 6 shown (12+ implied in sidebar) | authenticated admin |

---

## 3. Full Screen Inventory

### Marketing
- [ ] Landing — Hero (headline, demo/enroll CTAs, DNA helix visual, floating feature callouts)
- [ ] Why ContentDNA — 5-card feature grid (adaptive tests, analysis, personalization, prediction, all-in-one)
- [ ] Demo Test Preview — live 20-question widget + locked "Demo Analysis Preview" gauge
- [ ] How ContentDNA Works — 5-step process strip (Test → Analyze → Insights → Practice → Improve)
- [ ] Stats + Testimonial — 50,000+ students, 10L+ tests, 98% satisfaction, 4.8/5, student quote
- [ ] CTA Banner — gradient enrollment banner above footer
- [ ] Footer — Platform/Support/Company links, app store badges, socials

### Onboarding & Billing
- [ ] Login / Sign-up — phone + email, split-screen with branded left panel
- [ ] Verify OTP — 6-digit input, resend timer
- [ ] Choose Your Plan — Starter ₹499 / Premium ₹999 (most popular) / Pro ₹1799
- [ ] Secure Checkout — UPI / card / net banking / wallet
- [ ] Purchase Successful — confirmation, unlocked-features summary
- [ ] Access Restricted — paywall gate when dashboard opened with no active plan

### Student App
- [ ] Dashboard — Home *(fully specified in Section 4 below)*
- [ ] Tests Listing — tabs: All / Full Tests / Chapter Tests / AI Adaptive / Previous Year
- [ ] Test Details — syllabus by subject, instructions, Start Test
- [ ] Live Test — Desktop (timer, question palette, Mark for Review)
- [ ] Live Test — Mobile (same engine, single-question compact layout)
- [ ] Test Result — trophy state, score summary, View Detailed Analysis
- [ ] Detailed Analysis — what went well, where marks were lost, time pattern, subject breakdown
- [ ] Mistake Analysis — donut: concept gap / calculation error / silly mistake / missed / guessing
- [ ] Mobile — Result view
- [ ] Mobile — Performance view
- [ ] Mobile — Mistake Pattern view
- [ ] Practice / Study Material / Progress — sidebar items, not mocked in detail (scope in Phase 6)
- [ ] Bookmarks / Achievements / My Plan — sidebar items, not mocked in detail (scope in Phase 6)

### Admin Panel
- [ ] Admin Dashboard — active students, enrollments, tests live, AI questions generated, alerts
- [ ] Students List — filterable table: code, course, accuracy, predicted score, status
- [ ] Student 360° View — single-student profile, reuses student-side chart components
- [ ] Create Test — test name/type, subjects, question count, duration, scheduling
- [ ] AI Review Queue — AI-generated questions, confidence score, approve/reject/edit
- [ ] Test & Question Analytics — score distribution, top/bottom performers, per-question accuracy
- [ ] System Health & Notifications — service status, audit log, targeted notification composer
- [ ] Batches / Gradebook / Question Bank list / Subscriptions / Payments / Coupons / Admin Users / Role & Permissions — sidebar items, not mocked in detail

---

## 4. Deep Dive — Student Dashboard (Home)

Picked as the reference example because it's the highest-traffic screen (every session lands here) and exercises nearly every chart/data component the rest of the app reuses.

### Layout zones (top → bottom)
1. **Sidebar nav** — Home, Tests, Practice, Performance, Learning Analysis, Study Material, Progress, Bookmarks, Achievements, My Plan, Settings. Active route highlighted in blue.
2. **Greeting bar** — `"Good Morning, {name}"`, exam-target selector (NEET 2026), notification bell, plan badge.
3. **Next Best Step banner** — one AI-picked action (e.g. "Physics – Laws of Motion"), single CTA: Practice Now. Not buried in the stats.
4. **Stat strip** — Predicted Score, Rank, Overall Accuracy (ring gauge), Avg Time/Question, Tests Completed, Questions Attempted.
5. **Chart row** — Preparation Trend (line), Subject Performance (radar), Your Learning DNA (hexagon radar).
6. **Planning row** — Today's Plan checklist, Upcoming Test card, Recent Tests mini-table.

### Components to build once, reuse everywhere
`<Sidebar/>` · `<StatCard/>` · `<RadialGauge/>` · `<LineChart/>` · `<RadarChart/>` · `<ChecklistCard/>` · `<TestCard/>` · `<RecentTestsTable/>`

### Backing endpoint

```
GET /api/v1/student/dashboard
```

```json
{
  "student": { "name": "Tanishq", "plan": "Premium" },
  "predictedScore": { "value": 612, "max": 720, "deltaWeek": 14 },
  "rank": { "value": 4821, "outOf": 48920 },
  "accuracy": { "overall": 78 },
  "avgTimePerQuestion": 52,
  "testsCompleted": 14,
  "questionsAttempted": 2340,
  "nextBestStep": { "subject": "Physics", "topic": "Laws of Motion" },
  "preparationTrend": [ { "test": "T1", "score": 540 } ],
  "subjectPerformance": [ { "subject": "Botany", "accuracy": 82 } ],
  "learningDna": [ { "dim": "Speed", "score": 74 } ],
  "todaysPlan": [ { "task": "Physics Practice", "done": true } ],
  "upcomingTest": { "name": "NEET Full Test #05", "date": "2026-08-24" },
  "recentTests": [ { "name": "NEET Full Test #04", "score": 612 } ]
}
```

**Engineering note:** this is one aggregation endpoint, not eight separate calls. Every number on this screen is a rollup across all attempts — compute it via a Celery job on test submission and cache it (Redis). Never recalculate live on page load.

---

## 5. Build Plan — 10 Phases

Sizes are relative effort (S/M/L/XL), not calendar time. Work top to bottom — each phase should leave something a real user can touch.

### Phase 1 — Foundations & Design System `[L]` *(active)*
Stand up the monorepo, auth + roles, core schema, and a component library skinned to the tokens in Section 1, before any real screen exists.
- [ ] Phone+email OTP auth, JWT/session handling, role gate (student / admin)
- [ ] Core Postgres schema: users, roles, subscriptions, tests, questions, attempts, question_bank
- [ ] Base components: StatCard, Sidebar, Badge, Button, chart wrappers, DataTable
- [ ] Docker Compose local dev + CI/CD pipeline

### Phase 2 — Marketing Site `[M]`
The public site that sells the product and hosts the free demo.
- [ ] Public marketing pages (Next.js, static/ISR)
- [ ] Guest-mode demo test (20 Qs) reusing the real test engine, gated to a subset
- [ ] Locked "Demo Analysis Preview" that upsells enrollment

### Phase 3 — Onboarding, Plans & Billing `[M]`
Convert a visitor into a paying, logged-in student.
- [ ] OTP flow wired to Phase 1 auth
- [ ] Subscription model (Starter/Premium/Pro) + payment gateway (UPI/card/net-banking)
- [ ] Global access-gate middleware → redirect to Access Restricted with no active plan

### Phase 4 — Student Core: Dashboard & Test Engine `[XL]`
The heart of the product. See Section 4 for the full spec of the Dashboard screen.
- [ ] Dashboard aggregation endpoint (score, rank, trend, radar, plan, recent tests)
- [ ] Test-taking runtime: timer, answered/marked/current palette, autosave, submit flow
- [ ] Predicted-score and percentile calculation service

### Phase 5 — AI Analysis & Insights `[L]`
Turn a finished test into the "understand better" promise.
- [ ] Post-attempt Celery pipeline: classify wrong answers into mistake types, compute time pattern
- [ ] Weak-topic detection feeding the Next Best Step banner
- [ ] Per-question AI explanation generation, cached not regenerated on view

### Phase 6 — Student Extended Features `[M]`
Round out the sidebar so retention doesn't depend on tests alone.
- [ ] Topic-wise practice queue driven by Phase 5 weak-topic output
- [ ] Study material library (Cloudflare R2-backed)
- [ ] Plan management (upgrade/downgrade/renew), reusing Phase 3 billing

### Phase 7 — Admin Core: Dashboard & Students `[M]`
Give the academic/ops team visibility into the student base.
- [ ] Admin aggregation endpoint (active students, enrollments, live tests, pending review, alerts)
- [ ] Student directory with filters + 360 profile reusing student-side chart components

### Phase 8 — Admin Content & AI Question Pipeline `[L]`
Where question supply is created and quality-checked.
- [ ] PDF upload → OpenAI extraction/classification job (per SRS admin journey)
- [ ] Review queue with AI confidence score, approve/reject, edit-before-publish
- [ ] Test builder composing from approved question bank by subject/topic/difficulty

### Phase 9 — Admin Analytics & Operations `[M]`
Measurement and housekeeping once content and students exist.
- [ ] Score-distribution and top/bottom-performer views per test
- [ ] Question-level accuracy vs. difficulty analytics
- [ ] System health panel, audit log, targeted notification composer

### Phase 10 — Mobile Parity & Polish `[L]`
Ship React Native once the web product is stable, then tighten everything.
- [ ] React Native app (`apps/mobile`) reusing shared-types and API contracts from Phases 4–5
- [ ] Push notifications for test reminders
- [ ] Cross-surface QA, performance and accessibility pass

---

## 6. Open Items / Assumptions

- Several sidebar items (Practice, Study Material, Bookmarks, Achievements, most admin sub-pages) appear in nav but have no corresponding mockup — scoped into Phases 6/8/9 based on where they logically fit, not designed from a reference screen.
- Phase sizing is relative effort only; no calendar estimate is given since team velocity isn't known.
- If `Phases.md` already defines a different phase breakdown, reconcile against this file rather than maintaining two conflicting sequences — this one is scoped specifically to the UI mockups.
