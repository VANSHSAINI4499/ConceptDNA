# ConceptDNA — Phase Prompts for Claude Code

How to use this file:
- Make sure `CLAUDE.md` is in your repo root (Claude Code reads it automatically each session).
- Paste **one phase block below** into Claude Code as a single message.
- Wait for Claude Code to finish that phase and give you its manual test checklist.
- Test it yourself in the browser/app.
- Only when you're satisfied, move to the next phase's block. Don't paste two phases at once.

---

## PHASE 0 — Audit & Architecture (paste this first, always)

```
Read CLAUDE.md before doing anything else.

This is PHASE 0: audit only. Do NOT write or modify any feature code in this phase.

Inspect the existing ConceptDNA codebase and identify:
- frontend framework, backend framework, database
- authentication (including Google auth / Firebase if present)
- payment provider currently integrated (if any)
- email service currently integrated (if any)
- API structure, student/user model, test model, question model, result/performance model
- dashboard implementation, routing, middleware/auth guards
- existing subscription/payment logic
- PDF generation (if any)
- deployment configuration and environment variables (list names only, never values)
- existing admin functionality, storage, background jobs/queues

Do not assume a technology exists just because it's mentioned in requirements below — verify the
actual implementation in the code.

Requirements to map against (full list, source of truth):
1. Homepage: remove "ConceptDNA Numbers" section, Testimonials, unnecessary bottom sections,
   "Download App" option. Company menu keeps only About Us + Blog. Footer keeps only Instagram +
   WhatsApp (working links). Platform section must link to real platform/dashboard routes.
2. Demo Test: name entry mandatory before attempting, name persisted server-side tied to the
   attempt, result page shows the entered name.
3. Payment → Active Student: payment must succeed before a student is "active"; before payment no
   paid dashboard/content access; payment states Pending/Successful/Expired/Failed; status
   validated server-side, not just hidden in the UI.
4. Payment expiry: expired subscription locks the dashboard with message "Your access has expired.
   Please renew your plan to continue."
5. Payment success → automated confirmation email (student name, plan name, start date, validity/
   end date, access info, login/dashboard link) triggered only from a trusted backend payment
   confirmation, with idempotency against webhook retries.
6. Pricing: no hardcoded prices/plan names/validity anywhere — flexible pricing/package structure,
   not over-engineered.
7. Student dashboard: remove Preparation Trend (+graphs), Learning Analysis, Recovery Plan, Study
   Material. Study Material removed from UI only, architecture should still allow adding it later.
8. Test timing: accurate start/countdown/duration, auto-submit at zero, refresh/reopen must not
   reset the timer, timer synced to backend/server time (not just frontend setInterval).
9. Individual performance report per submission: total/correct/incorrect/unattempted questions,
   score, accuracy, time taken, question-wise, subject-wise, difficulty-wise — saved
   independently per test, never overwritten.
10. Downloadable PDF report per test, generated from trusted backend data (not frontend-supplied
    values), containing the same performance fields plus student name, test name, test date, and
    key insights.
11. Test History section listing every completed test (name, date, score, accuracy, time taken,
    view report, download PDF) — old tests must remain intact after new ones are added.
12. Future-only (do not build yet, but don't architecturally block): Personalized Mentor, Study
    Material, 15-day Main Test, Advanced AI Analysis, Webcam Proctoring, Advanced Anti-Cheating
    (event logging for tab-switch, fullscreen-exit, face-not-detected, multiple-faces, with future
    warning/flag/auto-submit actions).

Deliver:
A. Existing architecture summary (frontend/backend/DB/auth/APIs/payment/email/deployment/services)
B. A requirement-to-code status table for every numbered requirement above: mark each
   ✅ Already implemented / 🟡 Partially implemented / ❌ Missing / 🔴 Broken /
   ⚠️ Needs architectural change
C. For each requirement: existing files/components/API endpoints/DB models/services/middleware/
   config involved
D. Risks — especially payment, authentication, database, timer, authorization, email, PDF,
   existing data
E. A proposed phase plan (Phase 1 through Phase 10, matching the order in this file, unless the
   audit reveals a good reason to reorder — explain clearly if so)
F. A detailed Phase 1 plan and the exact files you expect to touch

Do not modify any code in this phase. Stop after delivering the audit and wait for me to say
"START PHASE 1".
```

---

## PHASE 1 — Homepage Cleanup & Navigation

```
Read CLAUDE.md. This is PHASE 1 — homepage only. Do not touch payment or test logic unless
strictly required for navigation.

Remove: "ConceptDNA Numbers" section, Testimonials section, unnecessary sections at the bottom of
the homepage, the "Download App" option.

Company menu: keep only "About Us" and "Blog" — remove every other option.

Footer: keep only Instagram and WhatsApp icons, both linking to the correct URLs.

Homepage "Platform" section: every relevant option must navigate to its real platform page/
dashboard route, not a placeholder.

Before editing: tell me exactly which files you plan to change and why. Then implement. Then show
me the key diffs/code changes.

Give me a manual testing checklist covering at minimum:
- [ ] Homepage loads without errors
- [ ] ConceptDNA Numbers section removed
- [ ] Testimonials removed
- [ ] Unnecessary bottom sections removed
- [ ] Download App option removed
- [ ] Company menu shows only About Us + Blog
- [ ] Instagram link opens the correct URL
- [ ] WhatsApp link opens the correct URL
- [ ] Every Platform section option opens the correct page/dashboard
- [ ] No broken routes / 404s
- [ ] Checked on desktop
- [ ] Checked on mobile
- [ ] Browser console has no new errors

Then stop and wait for my confirmation before Phase 2.
```

---

## PHASE 2 — Demo Test Name Flow

```
Read CLAUDE.md. This is PHASE 2 — demo test name only.

Flow: Demo Test → Enter Name (mandatory) → Attempt Test → Submit → Result.

- Block submission if the name field is empty.
- The name must be persisted server-side, tied to the specific test attempt — not only kept in
  frontend state.
- Verify and show me the DB relationship: Student/Demo Attempt + Name + Test Attempt + Result.
- Result page must display the entered name, e.g. "Great job, {name}! Here's your performance
  report."

Tell me the files you plan to touch and why, then implement, then show me the key changes.

Manual test checklist:
- [ ] Empty name blocks submission with a clear message
- [ ] Valid name allows progressing to the test
- [ ] Name with special characters / long name handled correctly
- [ ] Result page shows the exact name entered
- [ ] Name is visible in the database, correctly linked to the attempt
- [ ] Refreshing the result page still shows the correct name (not lost from state)

Stop and wait for my confirmation before Phase 3.
```

---

## PHASE 3 — Payment & Student Activation (critical phase)

```
Read CLAUDE.md. This is PHASE 3 — the most important phase. Do not implement a frontend-only fake
payment state.

Required behavior:
- Before payment: no paid dashboard access, no paid test-series access, account is not "active".
- Payment successful → student becomes Active → dashboard unlocked → purchased content
  accessible → student can log in.
- Payment status values: Pending, Successful/Active, Expired, Failed.
- Payment status must be validated on the BACKEND. Hiding UI elements on the frontend is not
  sufficient — implement real backend authorization/middleware that blocks paid routes/APIs for
  non-active students.
- Expired payment locks the dashboard with the message: "Your access has expired. Please renew
  your plan to continue."

Tell me the files/endpoints/middleware you plan to touch and why, then implement, then show me the
key changes.

Give me this manual testing matrix:

| Case | Expected result |
|---|---|
| Unpaid user | paid dashboard blocked, paid tests blocked |
| Pending payment | paid access blocked |
| Successful payment | student active, dashboard accessible, purchased content accessible |
| Failed payment | paid access blocked |
| Expired payment | dashboard locked, access blocked, expiry message shown |

Also include a Security/Authorization check: attempt to call the paid dashboard route and paid
test API directly (e.g. via curl/devtools) while unpaid or expired — confirm the backend rejects
it even if the frontend is bypassed.

Stop and wait for my confirmation before Phase 4.
```

---

## PHASE 4 — Payment Success → Enrollment → Email

```
Read CLAUDE.md. This is PHASE 4 — automated post-payment flow only.

Sequence, fully automated: Payment Successful → Automatic Enrollment → Confirmation Email →
Account Activated.

Email must include: student name, enrollment confirmation, package/plan name, start date,
validity/end date, access information, login information/dashboard link.

- Trigger the email only from a trusted backend/payment-confirmation mechanism (e.g. a verified
  webhook) — never merely because the frontend displays "Payment Successful".
- Implement idempotency so a webhook/event retry never causes duplicate enrollment or duplicate
  emails.

Tell me the files/endpoints you plan to touch and why, then implement, then show me the key
changes.

Manual test checklist:
- [ ] Complete a real (sandbox/test-mode) payment and confirm exactly one enrollment record is
      created
- [ ] Confirm exactly one confirmation email is sent, with all required fields correct
- [ ] Simulate the payment provider retrying the same webhook/event — confirm no duplicate
      enrollment and no duplicate email
- [ ] Confirm account shows as Activated immediately after

Stop and wait for my confirmation before Phase 5.
```

---

## PHASE 5 — Pricing Architecture

```
Read CLAUDE.md. This is PHASE 5 — pricing structure only. Pricing is not final yet.

- Do not hardcode price, package name, validity, or features anywhere in frontend or backend.
- Build a flexible pricing/package structure so price, name, validity, and features can be
  changed later, and new plans can be added, without code changes to unrelated parts of the app.
- Don't over-engineer — no need for a full admin UI unless one already exists; a clean, editable
  data structure/table/config is enough.

Tell me the files you plan to touch and why, then implement, then show me the key changes.

Manual test checklist:
- [ ] Change a price or package name in the data layer and confirm it updates everywhere it's
      displayed, with no code change needed
- [ ] Add a new hypothetical plan and confirm it can be added without restructuring existing code
- [ ] Confirm existing plans/checkout still work correctly after the change

Stop and wait for my confirmation before Phase 6.
```

---

## PHASE 6 — Student Dashboard Cleanup

```
Read CLAUDE.md. This is PHASE 6 — dashboard cleanup only.

Remove from the student dashboard: Preparation Trend (and its graphs), Learning Analysis,
Recovery Plan, Study Material.

- Study Material must be removed from the UI only — do not architect things in a way that blocks
  adding it back later.
- Keep the dashboard simple and focused on what's actually needed right now.

Tell me the files you plan to touch and why, then implement, then show me the key changes.

Manual test checklist:
- [ ] Preparation Trend and its graphs are gone
- [ ] Learning Analysis is gone
- [ ] Recovery Plan is gone
- [ ] Study Material is gone from the UI
- [ ] No broken imports/references from removed components
- [ ] Remaining dashboard sections still function correctly
- [ ] No new console errors

Stop and wait for my confirmation before Phase 7.
```

---

## PHASE 7 — Accurate Test Timing (high priority correctness)

```
Read CLAUDE.md. This is PHASE 7 — test timing only.

Requirements:
- Correct start time, correct countdown, correct duration.
- Automatic submission when time expires.
- Browser refresh or reopening the test must NOT reset the timer.
- Timer must be synchronized with backend/server time. Do not rely on setInterval() or
  frontend-only state as the source of truth — the backend must be the authority on whether a
  test has expired.

Tell me the files you plan to touch and why, then implement, then show me the key changes.

Manual test checklist (test every edge case):
- [ ] Timer counts down correctly from the right duration
- [ ] Refreshing mid-test preserves the correct remaining time
- [ ] Closing and reopening the test preserves the correct remaining time
- [ ] Opening the test in multiple tabs behaves correctly (no duplicated/conflicting timers)
- [ ] Timer behaves correctly under a slow/throttled network
- [ ] Timer stays correct after the device/browser sleeps and wakes
- [ ] Manually changing the system clock on the client does not fool the timer
- [ ] Test auto-submits exactly when the timer reaches zero
- [ ] A submission request arriving after expiration is rejected/handled correctly server-side

Stop and wait for my confirmation before Phase 8.
```

---

## PHASE 8 — Individual Test Performance

```
Read CLAUDE.md. This is PHASE 8 — performance report generation only.

After every test submission, generate and persist a report containing: Total Questions, Correct
Answers, Incorrect Answers, Unattempted Questions, Total Score, Accuracy, Time Taken,
Question-wise performance, Subject-wise performance, Difficulty-wise performance.

- Every test's performance must be saved independently — never overwrite a previous result.
- Verify the database relationships carefully (student ↔ test attempt ↔ report).

Tell me the files you plan to touch and why, then implement, then show me the key changes.

Manual test checklist:
- [ ] Complete two different tests as the same student
- [ ] Both reports persist independently, correctly linked to their own attempt
- [ ] All numbers (correct/incorrect/unattempted/score/accuracy/time) match what was actually
      answered
- [ ] Subject-wise and difficulty-wise breakdowns are accurate
- [ ] Completing a third test does not alter or overwrite the first two

Stop and wait for my confirmation before Phase 9.
```

---

## PHASE 9 — Test Report PDF

```
Read CLAUDE.md. This is PHASE 9 — PDF export only.

Add a "Download Report PDF" option after test submission. PDF must contain: Student Name, Test
Name, Test Date, Total Score, Accuracy, Correct/Incorrect/Unattempted, Time Taken, Subject-wise
performance, Question-wise performance, and key performance insights.

- Each test has its own separately downloadable report.
- Generate the PDF from trusted backend/result data — never from values supplied directly by the
  browser.

Tell me the files you plan to touch and why, then implement, then show me the key changes.

Manual test checklist:
- [ ] Download PDFs for two different tests
- [ ] Content in each PDF matches the backend data for that specific test
- [ ] Modifying frontend/request values does not change what appears in the downloaded PDF
- [ ] PDF is readable and correctly formatted (no cut-off content, correct sections)

Stop and wait for my confirmation before Phase 10.
```

---

## PHASE 10 — Test History

```
Read CLAUDE.md. This is PHASE 10 — test history only.

Add a Test History section to the dashboard showing, per completed test: Test Name, Date, Score,
Accuracy, Time Taken, View Report, Download PDF.

- Old tests must remain available and unchanged after new tests are completed — never
  overwritten or destroyed.

Tell me the files you plan to touch and why, then implement, then show me the key changes.

Manual test checklist:
- [ ] Complete three tests
- [ ] All three appear in Test History with correct individual data
- [ ] "View Report" works correctly for each row
- [ ] "Download PDF" works correctly for each row
- [ ] Completing a new test does not alter earlier history entries

Stop and wait for my confirmation before Phase 11.
```

---

## PHASE 11 — Future Architecture Readiness (no full feature builds)

```
Read CLAUDE.md. This is PHASE 11 — architecture readiness notes only. Do NOT build these features:
Personalized Mentor, Study Material, 15-day Main Test, Advanced AI Analysis, Webcam Proctoring,
Advanced Anti-Cheating.

Check that the current data model doesn't block adding these later — specifically that test
attempts/results already carry (or could easily carry): subject performance, question performance,
difficulty, accuracy, time management, attempt pattern, and historical progression, so future
Main Test comparisons and mentor logic can be built without a rebuild. Also check that the
architecture wouldn't prevent future event logging for proctoring (tab-switch, fullscreen-exit,
face-not-detected, multiple-faces) with future warning/flag/auto-submit actions.

Deliver a short "future readiness" note: what's already compatible, and what would need minor
extending later (do not implement the extensions now).

Stop after the note. This closes the P0/P1 roadmap.
```
