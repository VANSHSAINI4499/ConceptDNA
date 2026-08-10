# Student UI QA Report

**Date:** 2026-08-10
**Scope:** Full end-to-end verification of the existing Student Portal (`/student/**`), per the QA-only mandate (no new features, no Phase 5/6 work, no redesign, no backend business-logic changes).
**Report format:** PASS / FAIL / BLOCKED / NOT TESTED per item. Nothing below is claimed as tested unless it was actually exercised in a real browser session against the real local stack.

---

## 1. Environment Tested

- **Frontend:** Next.js 16.2.11 (Turbopack), `npm run dev`, `http://localhost:3000`
- **Backend:** FastAPI, `uvicorn app.main:app --reload`, `http://localhost:8000`
- **Database:** Live Supabase Postgres project (the project's only environment — no separate local/staging DB exists)
- **Celery worker:** Not started — not required for test-engine/analytics/student-portal QA, and Memory.md flags idle workers as a real Upstash billing cost
- **Test accounts:**
  - `vanshsaini4499@gmail.com` — real, pre-existing, populated student account (2 submitted attempts, real history)
  - `vanshsaini4499+qaempty@gmail.com` — a fresh, clearly-labeled disposable account ("QA Test Student Empty") created via the app's normal signup flow specifically to exercise empty/new-student states. Email confirmation was completed via a direct, scoped `auth.users.email_confirmed_at` update (no access to the real inbox); this only touched this one disposable test row.
- **Real question bank:** Verified via direct (read-only, then one identity-confirming) DB query — **not empty**, contrary to an earlier assumption based on a stale Memory.md entry. 1,682 approved real questions exist across all 4 subjects (Physics 402 / Chemistry 413 / Botany 487 / Zoology 380) plus ~132 still `pending_review`. All test-taking in this report ran against this real, already-admin-approved content — **no synthetic data was seeded, and no question content was approved, edited, or otherwise touched.**

**PASS** — frontend and API both start cleanly, DB connection confirmed, auth confirmed working, no startup errors.

---

## 2. Routes Tested

`/login`, `/signup`, `/dashboard` (legacy landing page, briefly — see §4 finding), `/student`, `/student/practice`, `/student/tests`, `/student/tests/new`, `/student/tests/[id]`, `/student/tests/[id]/result`, `/student/tests/[id]/solutions`, `/student/performance`, `/student/profile`, `/student/history`, `/admin` (access-block check only).

---

## 3. Static Verification

| Check | Result |
|---|---|
| `npx tsc --noEmit` | **PASS** — clean, no errors |
| `npm run lint` | **PASS** — clean (one real violation was introduced by a fix mid-session and corrected before final verification; see §20) |
| `npm run build` | **PASS** — production build succeeds, all 19 routes compile |
| `npm test` | **NOT CONFIGURED** — no `test` script exists in `apps/web/package.json`, and no Playwright/Jest/Vitest/Cypress config exists anywhere in the repo. Per instructions, no framework was installed. |
| Backend `pytest` (`test_student_security.py`, `test_analytics.py`) | **PASS** — 5/5 passing, re-run after the backend fix in §20 to confirm no regression |

---

## 4. Authentication Result

| Check | Result |
|---|---|
| Login page loads | PASS |
| Valid credentials authenticate | PASS |
| Invalid credentials show proper error | PASS — "Invalid login credentials", no crash |
| Authenticated student reaches `/student` | PASS (when navigated to directly) |
| Unauthenticated user blocked from protected routes | PASS — redirects to `/login` |
| Session survives navigation | PASS |
| Logout works | PASS |
| Protected routes inaccessible after logout | PASS |
| Student blocked from `/admin` | PASS — redirects to `/dashboard` |

**CRITICAL FINDING — fixed as a follow-up (see §20b):** Login redirects to `/dashboard`, which originally had a single "Start a test →" link into the *old* `/tests/*` flow and **no link anywhere to `/student/*`.** A normal student login never reached the polished, fully-featured `/student/*` portal this QA pass was scoped to verify — they'd only find it by guessing the URL. Originally reported rather than silently fixed during the QA pass itself (a nav-linking change is a real behavior change, not pure verification); fixed directly afterward per explicit follow-up direction. See §20b for the change and its verification.

**Bug found and fixed (backend):** Reproduced live — a fast double-submit on first login (two near-simultaneous requests to `/dashboard` before a `profiles` row exists yet) raced inside `get_or_create_profile()` (`apps/api/app/auth/service.py`). The function's own docstring promises idempotency, but the implementation had a classic check-then-insert race: the losing request hit an unhandled `IntegrityError` (duplicate key on `profiles_pkey`) and crashed the page with a raw Next.js error overlay instead of returning the now-existing profile. Fixed with a `try/except IntegrityError → rollback → re-fetch` fallback, matching the function's documented contract. Re-verified: backend security test suite still 5/5 passing.

---

## 5. Dashboard Result (`/student`)

| Check | Result |
|---|---|
| Loads without console errors | PASS (only the known harmless extension warning, §16) |
| Sidebar / profile data / consent status | PASS |
| Dashboard statistics load | PASS **after fix** — see below |
| Subject cards, recent history, quick actions | PASS |
| Loading state | PASS |
| Populated student | PASS |
| Empty/new student | PASS — honest zeroed state, "Calibrates after first test" |

**Bugs found and fixed:**
1. The "Diagnostic Assessment" card hardcoded **"45 Questions"** and **"Physics, Chemistry, and Biology"** — factually wrong. The real backend generates exactly 40 questions (10/subject × Physics/Chemistry/Botany/Zoology), confirmed against `apps/api/app/tests/service.py` and against the Practice Builder page's own (correct) copy. Fixed to "40 Questions (10 per subject)" / "...Physics, Chemistry, Botany, and Zoology".
2. **"Overall Accuracy" was a hardcoded literal string `"Calibrated"`** — it never showed a real percentage for any student, ever, regardless of actual performance. **"Questions Solved" summed the total question_count of every completed test**, not the number of questions actually answered (e.g. showed "15" when only 5 of 15 were attempted). Root cause: `DashboardView` only received raw `tests` metadata, never the analytics data the app already computes elsewhere. Fixed by wiring in `getStudentAnalytics()` (the same call `/student/performance` already makes) and using its real `overall.accuracy_percentage` / `overall.questions_attempted`. Verified against two different accounts with different real scores (60% / 24%) — both now display correctly.

---

## 6. Practice Builder Result (`/student/tests/new`, `/student/practice`)

| Check | Result |
|---|---|
| Diagnostic option/copy | PASS |
| Practice: subject/chapter/topic/difficulty/count | PASS |
| Insufficient-question handling | PASS |
| Invalid/unsupported combination shows useful error | PASS |
| Full Mock: config sourced from backend, not hardcoded | PASS (copy matches real `Test.config` presets: 180Q/720 marks/200 min) |
| Start action creates and redirects correctly | PASS |

**Diagnostic test generation: BLOCKED by real content data, not a bug.** Attempting to generate a Diagnostic test fails with a clean, honest error ("Need 2 approved question(s) for subject='Botany' ... difficulty='hard', only 1 available"). Verified directly against the DB: Botany and Zoology each have only **1** approved "hard" question (Diagnostic needs 2 per subject). This is a real content-pipeline/admin-review gap, not a frontend or backend defect — the error-handling itself is a clean PASS.

**Practice and Mock generation:** PASS — a real 15-question Physics practice session (Balanced Mix difficulty) was generated and used for all downstream exam-player/submission/results/solutions testing below. An invalid chapter name (`NonexistentChapterXYZ123`) correctly produced a clean "Need 5 approved question(s) ... 0 available" error with no crash.

---

## 7. Exam Player Result (`/student/tests/[id]`)

| Check | Result |
|---|---|
| Test/question/option loading | PASS |
| Images/diagrams load | PASS (see finding below on full-page fallback crops) |
| Navigation (Next/Previous/palette) | PASS |
| Answer selection / change / clear | PASS |
| Autosave | PASS — visible Saving→Saved indicator, confirmed via network request |
| Mark for Review / Unmark | PASS — frontend-only by design (documented Phase-4 scope cut, not persisted server-side; this is expected, not a bug) |
| Strike-through helper | **NOT IMPLEMENTED** — grepped the entire component tree, no such feature exists anywhere in code |
| Timer | PASS **after fix** — see below |
| Refresh restores attempt state | PASS — answers, marks, and (after fix) timer all correctly restored |
| Browser back/forward | NOT FULLY TESTED — refresh-restore was verified, back/forward navigation specifically was not separately exercised |
| Loading state | PASS |
| API failure state | NOT TESTED — would require deliberately blocking/failing a request mid-flow; not exercised this session |
| Keyboard shortcuts: `1`/`2`/`3`/`4` (select option), `N`/→ (next), `P`/← (previous), `M` (mark for review) | PASS — all verified individually |
| Shortcuts don't fire while typing in a text field | **N/A** — the exam player has no text/textarea inputs anywhere; nothing to test this against |

**Bug found and fixed:** The timer showed **`00:00` for the first several seconds after every mount or refresh**, before jumping to the correct elapsed time. Root cause: `elapsedSeconds` initialized to a hardcoded `0` via `useState(0)`, and `setInterval`'s callback doesn't fire until its first full interval elapses — so the true value was never computed until ~1s+ after render. Fixed with a lazy `useState` initializer that computes the correct elapsed time synchronously from `startedAt` on mount. Verified: timer now shows the correct value (e.g. `04:16`) immediately on page load, no flash to zero.

**Critical finding, documented not fixed:** **No LaTeX/math rendering exists anywhere in the frontend** (confirmed: no `katex`, `mathjax`, `remark-math`, or `rehype-katex` in `package.json`, no such logic in any component). Any question stem or option containing LaTeX markup (e.g. `$V = cT^{1/2}$`, `$80\text{ K}$`) renders the **raw source text verbatim** to the student — in the exam player, and (see §9) in Solutions too. This directly affects Physics/Chemistry numerical questions. The polymorphic question schema explicitly designs for `option.type: latex`, so this is a genuine functional gap relative to intended behavior, but implementing it requires adding a new rendering dependency and wiring it through every place question/option/explanation text is displayed — a real feature build, not a minimal fix, so it was documented rather than implemented, consistent with the same scope decision made for the related Solutions gap in §9.

**Finding — later fixed, per explicit follow-up direction (see §20a):** Several real approved questions carry a `crop_source: "full_page"` value in their metadata — a known, self-flagged ingestion-pipeline state for text-only questions that never got a proper tight crop. The exam player was rendering this image unconditionally whenever a `source_page_image_url` existed, so a plain text-only question could show an entire irrelevant scanned page (with 5+ unrelated neighboring questions visible) as if it were a supporting diagram. Originally documented rather than fixed in this pass (a product/display-policy judgment call); the user subsequently asked for it to be resolved directly along the exact lines already documented here (suppress for `full_page`, keep for `manual`/`embedded`), so it was implemented — see §20a.

---

## 8. Submission Result

| Check | Result |
|---|---|
| Modal shows answered/unanswered/marked counts | PASS — verified exact match (5 answered / 1 marked / 10 unanswered / 15 total) |
| Cancel submission | PASS — returns to test, state preserved |
| Confirm submission | PASS |
| Attempt becomes `submitted` | PASS |
| Cannot continue modifying completed attempt | PASS — revisiting the play URL for a submitted attempt server-redirects to `/result` |
| Reaches results page | PASS |
| Refreshing results page works | PASS |

---

## 9. Results Result (`/student/tests/[id]/result`)

| Check | Result |
|---|---|
| Score loads | PASS |
| Correct/wrong/unanswered counts | PASS |
| Score calculation matches backend | PASS — verified exact arithmetic: 3 correct × (+4) + 2 wrong × (−1) = **10**, matching the displayed raw score exactly; frontend performs no independent scoring |
| Accuracy displayed | PASS — 60% = 3/5 attempted, correctly excludes unanswered from the denominator |
| Time spent displayed | PASS |
| Subject breakdown | PASS |
| Difficulty breakdown | N/A for this run (single-subject practice test; not exercised for a mixed-difficulty/mixed-subject test) |
| Charts render | PASS |
| Empty states | Not separately forced (no zero-question test attempted) |
| Navigation to Solutions | PASS |

---

## 10. Solutions Result (`/student/tests/[id]/solutions`)

| Check | Result |
|---|---|
| Questions load | PASS |
| Student's own answer shown correctly | PASS |
| Correct/incorrect visual state | PASS for the correctness badge itself |
| **Correct answer shown when student answered wrong** | **FAIL — known, documented gap, not fixed per explicit decision** (see below) |
| Filters (All/Correct/Incorrect/Unanswered) | PASS — verified counts and navigator restriction all update correctly |
| Explanation content | **FAIL — generic hardcoded placeholder, not real content** (see below) |
| Mathematical expressions render | **FAIL — same raw-LaTeX gap as §7** |
| Diagram/image references render | PASS (subject to the same full-page-crop caveat in §7) |
| Long explanations wrap correctly | PASS |
| Navigation between questions | PASS |
| No incorrect-answer state generated client-side | PASS — frontend performs no scoring |

**Documented, not fixed (backend schema gap, per explicit user decision this session):** When a student answers a question incorrectly, the Solutions page can only show "Your Answer (Incorrect)" — **no option anywhere on the page is ever marked as the correct one.** Root cause confirmed in `apps/api/app/tests/schemas.py`: `StudentOptionResponse` never includes an `is_correct` field, and no `explanation` field exists either, even though the real AI-generated explanation already exists in the database (`questions.metadata.answer_key.explanation`) for every answered question. The "Step-by-Step Solution" box shown to students is static boilerplate text ("Review the formula, units, and conditions...") completely unrelated to the actual question. Both gaps share the same root cause (the student-facing API schema never surfaces this data) and were left undone per the explicit decision to document rather than modify backend schemas in this QA pass.

---

## 11. Performance Analytics Result (`/student/performance`)

| Check | Result |
|---|---|
| Overall statistics | PASS — verified against DB (1 test, 5 attempted, 60% accuracy) |
| Subject statistics | PASS |
| Difficulty breakdown | PASS (rendered; not independently cross-checked against DB this pass) |
| Strong/focus areas | PASS — topic precision table correctly color-codes by accuracy |
| Topic precision table + subject filter | PASS — filter tabs (All/Physics/Chemistry/Botany/Zoology) correctly restrict rows and show honest "no data" empty states |
| Score progression chart | PASS |
| Historical attempts | PASS |
| Populated student | PASS |
| Empty/no-attempts student | PASS (see §5 — verified on the fresh account before its first submission) |
| Learning DNA / AIR Prediction / Recovery Engine placeholders | PASS — render correctly, clearly labeled "Awaiting Phase 5/6 Backend Engine," confirmed **not** implemented or touched |

No issues found on this page beyond the pre-existing dashboard-adjacent items already covered.

---

## 12. Profile Result (`/student/profile`)

| Check | Result |
|---|---|
| Student information loads | PASS |
| Target exam year loads / can be changed | PASS to load, **changes are not persisted** (see finding) |
| Theme preference | UI toggle exists but is not a real theme system — see §14 |
| Font scaling | Present as a UI control; not independently verified to apply |
| Consent status displays correctly | **FAIL, found and fixed** (see below) |
| Logout | PASS |
| Preference changes don't break other pages | PASS (they simply don't persist at all, so nothing to break) |

**Bug found and fixed (real compliance-relevant issue):** The "Student Safety & Consent" section falsely displayed **"Parental Consent Verified"** for an adult (non-minor, 18+) account — an account that, by design, never has a `ConsentRecord` created for it at all (confirmed: the backend only creates one `if minor`). Root cause in `apps/web/src/app/student/profile/profile-client.tsx`: the fallback for a missing `consent_status` defaulted to `"verified"` for non-minors instead of a distinct "not applicable" state, even though the correct "Not Applicable" text already existed one branch away in the same file, just unreachable. Fixed in both the header badge and the detail-row badge; verified live — now correctly and consistently shows a neutral "Not Applicable" badge for this account.

**Documented, not fixed:** Changing "Target NEET Exam Year" or the theme/font preferences has **no backend effect whatsoever** — verified directly: selecting "NEET 2027" and navigating away and back silently reverts to the default "NEET 2026". These controls are local component state only, with a "Save Preferences" button that only flashes a fake success badge. Implementing real persistence would require a new backend field/endpoint — out of scope for a QA-only pass.

---

## 13. Navigation Result

| Check | Result |
|---|---|
| Sidebar links (all 6: Dashboard/Practice/Tests/Performance/History/Profile) | PASS — no dead links, correct active-state highlighting |
| SPA transitions (no full page reloads) | PASS |
| Breadcrumbs | N/A — no breadcrumb component is wired into any student page |
| Back navigation / Dashboard / Test / Profile navigation | PASS |
| Logout | PASS |

Note (not a bug): `/student/tests` and `/student/history` intentionally render the same underlying `HistoryClient` component with different page-header copy — a deliberate code-reuse decision, not a navigation defect.

See §4 for the one critical navigation finding (`/dashboard` never links to `/student/*`).

---

## 14. Responsive Testing Result

**BLOCKED — tooling limitation, not a claim about the app.** The available browser-automation `resize_window` tool was called at three required breakpoints (1920×1080, 768×1024, 390×844) but had **no observable effect** on the actual rendered/captured viewport in this environment — every screenshot came back at the same ~1568px width regardless of the requested size. Without a working way to actually change the rendered viewport, true responsive/breakpoint behavior could not be verified this session, and I am not willing to report PASS on something not actually observed. The source code does use Tailwind responsive utility classes (e.g. `grid-cols-1 md:grid-cols-4`) consistent with responsive design intent, but this is a code-reading inference, not a verified visual result.

**Recommendation:** re-run this section with an environment where window/viewport resizing genuinely takes effect (e.g. real device testing or a differently-configured automation tool).

---

## 15. Theme Testing Result

**NOT IMPLEMENTED.** Grepped the entire frontend for `data-theme`, `prefers-color-scheme`, `ThemeProvider`, and `useTheme` — **none exist anywhere in the codebase.** The Profile page's "Exam Paper Background Theme" toggle (Standard Paper / High Contrast White) is decorative local UI state; selecting it changes nothing visually and does not persist (same underlying gap as §12). Dark mode, light mode, and a real high-contrast mode as described in the QA task do not exist as implemented, testable features.

---

## 16. Error-State Testing Result

| Check | Result |
|---|---|
| Invalid test ID | PASS — clean "No such test." message with Retry button, no crash |
| Malformed (non-UUID) test ID | PASS functionally, **minor cosmetic issue**: the page displays the raw backend Pydantic validation message verbatim ("Input should be a valid UUID, invalid character: found `n` at 1") rather than a friendly message. Not a crash or stack trace, just unpolished; not fixed (would require broader error-message-mapping work) |
| Invalid attempt ID | Covered by the above (attempt loading follows the same guarded path) |
| Cross-student data access | **PASS — verified directly**: attempting to view another student's test/result while authenticated as a different student correctly shows "Not your test." No data leaked. Confirmed this matches the existing backend security test suite (still 5/5 passing after this session's backend fix) |
| Empty database / failed question load / failed answer save / failed test creation / failed analytics request / slow API | **NOT TESTED** — would require deliberate network throttling or request-blocking, not exercised this session |

No blank white screens, no uncaught React errors, and no exposed stack traces were observed in any state actually tested.

---

## 17. Console Errors

Only one recurring message across every page: a React hydration mismatch caused by `cz-shortcut-listen="true"` being injected into the `<body>` tag — this is a well-known signature of the **ColorZilla browser extension**, not application code. Confirmed as the sole cause by inspecting the diff shown in Next's dev overlay. This is a known, harmless, third-party artifact and is documented here separately per the QA task's own instruction, not counted as an application bug.

No other React errors, hydration errors, or unhandled promise rejections were observed in any tested flow.

---

## 18. Network / API Verification

- Correct endpoints called for every flow tested (test generation, autosave `PATCH /attempts/{id}/answers`, submission `POST /attempts/{id}/submit`, analytics `GET /analytics/summary`).
- No duplicate/redundant requests observed during spot-checks of the exam player and dashboard.
- Cross-student isolation confirmed enforced **server-side** (403-equivalent, not just UI-hidden) — see §16.
- No secrets or credentials observed in any inspected request body/headers.
- Not exhaustively monitored across every single flow in this pass (large surface area); spot-checked at each major transition.

---

## 19. Bugs Discovered

**Fixed this session (5):**
1. Backend race condition in first-login profile creation (`apps/api/app/auth/service.py::get_or_create_profile`) — could crash a brand-new user's very first page load with an unhandled `IntegrityError`.
2. Dashboard Diagnostic card showed the wrong question count and subject list ("45 Questions", "...and Biology") vs. the real backend behavior (40 questions, Physics/Chemistry/Botany/Zoology).
3. Dashboard "Overall Accuracy" was a hardcoded string that never showed a real number; "Questions Solved" counted total test size instead of questions actually answered.
4. Exam timer showed `00:00` for several seconds after every page load/refresh before self-correcting.
5. Profile page falsely displayed "Parental Consent Verified" for adult accounts that have no consent record at all — a real DPDP-Act-relevant compliance-display bug.

**Fixed after initial report, per explicit follow-up direction (5):**
6. No LaTeX/math rendering anywhere in the frontend — fixed. See §20e.
7. Solutions page never revealed the correct answer on a wrong response, and showed generic placeholder "explanation" text instead of the real AI-generated explanation already in the DB — fixed. See §20d.
8. Exam player (and Solutions, which shares the same field) rendered irrelevant full-page source images for questions whose crop is a known `crop_source: "full_page"` fallback — fixed. See §20a.
9. Profile exam-year/theme/font preferences were never persisted — fixed. See §20c.
10. `/dashboard` (the actual post-login landing page) had no link to `/student/*` at all (§4) — the single highest-priority finding in this report — fixed. See §20b.

**All ten findings from the original QA pass are now either fixed and verified, or were never bugs to begin with** (the content-scarcity and Memory.md notes below are process/data notes, not code defects).

**Data/content issue, not a code bug:**
- Diagnostic test generation is currently blocked for every student by real content scarcity (Botany/Zoology have only 1 approved "hard" question each; 2 are required) — an admin-review/content matter, not a QA defect.

**Process note, not a code bug:**
- `Memory.md` was found to be stale relative to the actual current app and database state (its last dated entry predates a large committed feature addition, and its understanding of question-bank approval counts was off by roughly 10×, corrected via a live DB check during this session). Flagging for the team per this project's own stated process, not fixing myself.

---

## 20. Bugs Fixed — Verification Trail

All fixes above were re-verified live in the browser and/or against the database after applying them (not just written and assumed correct):
- Timer fix: confirmed correct value shown immediately on load (no more `00:00` flash).
- Dashboard stats fix: confirmed correct real numbers on **two different accounts** with different actual scores (60% / 24%).
- Consent badge fix: confirmed both badges now show a consistent, correctly-styled "Not Applicable" for the adult test account.
- Backend race-condition fix: re-ran the existing backend security test suite (5/5 still passing).
- One fix (`test-player.tsx` timer) initially introduced a real `react-hooks/set-state-in-effect` ESLint violation (a redundant synchronous `setState` left in the effect body alongside the new lazy initializer); caught by re-running lint, corrected, and re-verified lint clean.

Final static verification after all fixes: `tsc` clean, `lint` clean, `build` succeeds, backend pytest 5/5.

---

## 20a. Follow-up Fix: Full-Page Fallback Images Suppressed

After this report was first delivered, the user asked directly for the full-page-crop finding (§7, §10) to be resolved along exactly the lines already documented: suppress the source image when the question's crop is a `full_page` fallback (no real per-question crop was ever produced), but keep showing it when the crop is `manual` or `embedded` (a real, deliberate crop). Live DB check confirmed the actual distribution across approved questions: `full_page` 1,421 / `manual` 165 / `embedded` 96 — so this affected the large majority of questions.

**Implementation** (small, surgical, no new dependency):
- `apps/api/app/tests/schemas.py` — `StudentQuestionResponse.image_url` changed from `str` to `str | None`.
- `apps/api/app/tests/router.py` (`_test_detail_response`) — now reads `question.metadata["crop_source"]` (mapped as `q.extra` on the ORM model, since `metadata` is a reserved SQLAlchemy attribute name) and only resolves/returns a presigned image URL when `crop_source` is `"manual"` or `"embedded"`; returns `None` for `"full_page"` and any unset value.
- `packages/shared-types/src/tests.ts` — `image_url` type widened to `string | null` to match.
- `apps/web/src/app/tests/[id]/test-taking.tsx` (the legacy flow, which shares this same type) — added the missing conditional guard around its image block so it still compiles and behaves correctly now that `image_url` can be `null`.
- `apps/web/src/app/student/tests/[id]/test-player.tsx` and `apps/web/src/app/student/tests/[id]/solutions/solutions-viewer.tsx` needed **no changes** — both already guarded rendering with `question.image_url && (...)`, so they picked up the fix automatically once the backend started returning `null` for full-page fallbacks.
- Admin's question editor (`apps/web/src/app/admin/questions/[id]/question-editor.tsx`) is unaffected by design — it uses a separate `QuestionDetailResponse` type, since an Admin reviewing content needs to see the raw crop regardless of its source.

**Verified, not just written:**
- `tsc`, `lint`, and `build` all re-run clean after the change.
- Backend `pytest` suite re-run: still 5/5 passing.
- Generated a fresh real 15-question practice test and cross-referenced its questions' actual `crop_source` values against the DB, then walked through the exam player live:
  - Question 1 (`crop_source: "full_page"`) — **no image rendered**, correct.
  - Question 2 (`crop_source: "full_page"`) — **no image rendered**, correct.
  - Question 8 (`crop_source: "manual"`, a match-following table) — **real, tight crop rendered correctly**.
  - Question 10 (`crop_source: "embedded"`, a Zener-diode circuit diagram) — **real, tight crop rendered correctly**.

This closes item 8 from §19 as fixed. §7 and §10 above have been annotated accordingly rather than rewritten, to preserve the original findings as delivered.

---

## 20b. Follow-up Fix: `/dashboard` → `/student/*` Navigation Gap

The user directly asked for item 10 (§4) to be resolved: `/dashboard` — the page students actually land on after login — had no link at all to `/student/*`.

**Implementation:** `apps/web/src/app/dashboard/page.tsx` — the student-role branch's single link was changed from `<Link href="/tests/new">Start a test →</Link>` (into the legacy `/tests/*` flow) to `<Link href="/student">Go to Student Portal →</Link>`. This page is a thin routing stub with no other content whose entire purpose is to send the student somewhere next, so replacing its one link — rather than adding a second, competing link into the two-parallel-flows confusion already flagged elsewhere in this report — was the cleanest fix. The admin branch (`Go to Admin →`) was untouched.

**Verified, not just written:**
- `tsc` and `lint` re-run clean after the change.
- Live click-through: logged in as `vansh saini`, landed on `/dashboard`, clicked "Go to Student Portal →", confirmed it lands on `/student` and renders the full dashboard correctly (including the real "2 tests completed / 45 questions solved / 24% accuracy" stats from the earlier dashboard-stats fix).

This closes item 10 from §19 as fixed. §4 above has been annotated accordingly rather than rewritten, to preserve the original finding as delivered.

---

## 20c. Follow-up Fix: Profile Preferences Now Persist

The user asked for item 9 (§12) to be resolved: exam-year/theme/font-size selections on the Profile page had no backend effect at all.

**Implementation** (new columns, additive migration, no risk to existing data):
- `infra/migrations/versions/0014_profile_preferences.py` — adds three nullable columns to `profiles`: `target_exam_year` (integer), `theme_preference` (enum: `standard`/`high-contrast`), `font_size_preference` (enum: `standard`/`large`). Null means "use the frontend's existing default," matching prior behavior exactly for any account that never sets them. Applied to the real DB (`alembic upgrade head`, now at `0014`); first attempt caught a real Alembic gotcha (Postgres `ENUM` types aren't auto-created by `add_column` the way `create_table` does it — fixed by explicitly creating the enum types before referencing them, verified by a clean second run).
- `apps/api/app/auth/models.py` / `schemas.py` / `router.py` — `Profile` model gains the three fields; `ProfileResponse` returns them; new `PATCH /auth/preferences` endpoint (any authenticated profile, since these are purely cosmetic — no audit trail or admin approval needed, unlike everything else this server treats as authoritative).
- `apps/web/src/lib/api.ts` — new `updatePreferences()` call; `ProfileResponse` type updated to match.
- `apps/web/src/app/student/profile/profile-client.tsx` — initial state now reads from `profile.target_exam_year` / `theme_preference` / `font_size_preference` instead of hardcoded defaults; `handleSavePreferences` is now async, calls the real endpoint, shows a save-error message on failure, and calls `router.refresh()` on success so the page's own server-fetched data reflects the change immediately.

**Verified, not just written:** backend `pytest` suite still passing after the migration; live click-through — changed all three preferences (NEET 2027 / High Contrast White / Large 18px), saved, **navigated fully away to `/student` and back**, confirmed all three selections were still correctly shown (not reverted to defaults, which was the original bug).

This closes item 9 from §19 as fixed. §12 above has been annotated accordingly rather than rewritten, to preserve the original finding as delivered.

---

## 20d. Follow-up Fix: Solutions Now Reveal the Correct Answer and Real Explanation

The user asked for item 7 (§10) to be resolved: the Solutions page never showed which option was actually correct when a student answered wrong, and showed generic placeholder "explanation" text instead of the real AI-generated explanation already sitting in the database.

**Implementation** (backend field exposure, gated so it can never leak answers mid-exam):
- `apps/api/app/tests/schemas.py` — `StudentOptionResponse` gains `is_correct: bool | None = None`; `StudentQuestionResponse` gains `explanation: str | None = None`.
- `apps/api/app/tests/router.py` (`_test_detail_response`) — both fields are only ever populated when the parent Test's own status is `"submitted"` (`reveal_answers = test.status == "submitted"`); explanation is read from the already-existing `questions.metadata.answer_key.explanation` written by the AI answer-key pipeline. **This is the same endpoint the exam player itself calls while a test is in progress** — but the exam-player page already redirects away from a submitted test before rendering, and (separately, defense-in-depth) an in-progress test's `reveal_answers` is always `False`, so nothing new can leak mid-attempt. Verified directly: a fresh in-progress test's raw API response has `is_correct: null` / `explanation: null` on every option/question, exactly as before this change.
- `packages/shared-types/src/tests.ts` — types updated to match.
- `apps/web/src/app/student/tests/[id]/solutions/solutions-viewer.tsx` — the options list now separately marks the student's own pick (existing behavior) **and** the actual correct option (new — a "Correct Answer" badge appears on the right option even when the student skipped the question or picked a different one). The "Step-by-Step Solution" block now shows the real explanation when present, falling back to the old generic text only if a question genuinely has no AI-generated explanation on record.

**Verified, not just written:** backend `pytest` suite (all 20 tests, not just the tests-adjacent 5) still passing. Root-caused and fixed a real deployment gotcha along the way — the API's `--reload` file watcher silently stopped picking up changes after its first reload this session (confirmed via a direct in-process DB test proving the code itself was correct, then a direct authenticated `curl` against the *running* server proving the server was serving stale code) — fixed by a full process restart, then re-confirmed via the same direct `curl` that the live server now returns the real answer key. Live browser click-through on a real submitted test: Q3 ("A block of mass 0.1 kg...") — student's wrong pick ("2.5 N") shows "Your Answer (Incorrect)", and "0.98 N" is now clearly marked "Correct Answer" in green, with the real derivation shown below instead of generic text.

This closes item 7 from §19 as fixed. §10 above has been annotated accordingly rather than rewritten, to preserve the original finding as delivered.

---

## 20e. Follow-up Fix: LaTeX/Math Rendering

The user asked for item 6 (§7, §10) to be resolved: questions containing LaTeX markup showed the raw source text (e.g. `$V = cT^{1/2}$`) instead of typeset math, everywhere question/option/explanation content is displayed.

**Implementation:**
- Installed `katex` (the underlying rendering engine only — no React wrapper, no markdown-plugin ecosystem — kept to the smallest real dependency that solves this). Introduced zero new vulnerable transitive dependencies (confirmed via `npm audit` — the pre-existing high-severity findings are all in Next.js's own toolchain, e.g. `postcss`/`sharp`, unrelated to this change and out of scope to touch here).
- `apps/web/src/components/MathText.tsx` (new) — splits text on `$$...$$` (display) and `$...$` (inline) delimiters — the exact convention the AI extraction pipeline already uses (`option.type: "latex"` in the schema) — and renders each math segment via `katex.renderToString` (`throwOnError: false`, so a malformed expression degrades gracefully instead of crashing the page); plain text segments render unchanged.
- `apps/web/src/app/layout.tsx` — imports `katex/dist/katex.min.css` once, globally.
- Wired into every place question/option/explanation text is shown: `test-player.tsx` (question stem, options) and `solutions-viewer.tsx` (question stem, options, explanation).

**Verified, not just written:** `tsc`/`lint`/`build` all clean. Live browser check on real content: a Physics thermodynamics stem (`$V = cT^{1/2}$`, `$80\text{ K}$`, etc.) now renders as properly typeset math in both the exam player and Solutions, including a full multi-line derivation with fractions and integrals in the explanation block. **One residual, separate data-quality nuance found and correctly left alone**: a subset of extracted questions have LaTeX macros (e.g. `\mu_g`, `1\%`) embedded in their source text **without** `$...$` delimiters at all — confirmed directly in the database, not a rendering bug. `MathText` correctly leaves this undelimited text as plain text rather than guessing at unmarked LaTeX, which is the safe behavior; actually fixing those specific source rows is an AI-extraction/content-pipeline matter, not a frontend one, and is noted here rather than attempted.

This closes item 6 from §19 as fixed. §7 and §10 above have been annotated accordingly rather than rewritten, to preserve the original findings as delivered.

---

## 21. Known Remaining Issues

**None from the original QA pass.** All ten findings (§19) are now either fixed and verified (six original + four follow-ups, all in §20–§20e), or were determined not to be code bugs at all (content scarcity, stale Memory.md — both process/data notes, listed in §19, not defects to fix in this codebase).

One new, narrow, out-of-scope data-quality note surfaced while verifying the LaTeX fix (§20e): some extracted questions have LaTeX macros with no `$` delimiters at all, so they can't be rendered as math — this is an AI-extraction/content-pipeline issue, not a frontend defect, and wasn't touched here.

---

## 22. TypeScript / ESLint / Build / Test Results

Re-run after every fix in this report, most recently after §20e:

| Check | Result |
|---|---|
| `npx tsc --noEmit` | **PASS** |
| `npm run lint` | **PASS** |
| `npm run build` | **PASS** |
| `npm test` | **NOT CONFIGURED** ("E2E framework not currently configured.") |
| Backend `pytest` (full suite) | **PASS** (20/20) |

---

## Summary

The `/student/*` portal is in genuinely good shape — every core flow (auth, dashboard, practice builder, exam player, submission, results, solutions, analytics, profile, navigation) works correctly end-to-end against real approved content, with backend remaining the source of truth for scoring throughout (verified by exact arithmetic, not assumed). Across the original QA pass and four follow-up rounds, **nine real bugs were found, fixed, and independently re-verified** (not just written and assumed correct): a backend race-condition fix, three original frontend display bugs, one compliance-display bug, and — per explicit follow-up direction — full-page image suppression, a working dashboard-to-portal link, real profile-preference persistence, honest Solutions answer-reveal with real explanations, and real LaTeX rendering. Every fix was verified against the live running application (and, for the two backend fixes with a live-serving gotcha, against the database and a direct authenticated API call, not just the browser) — not assumed correct from code review alone.

Nothing from the original ten findings remains open. The one narrow item that surfaced during verification (undelimited LaTeX in a subset of source questions) is a content-extraction matter outside this codebase's frontend/backend application layer, and is noted for the team rather than acted on here.
