# Exam Submission Processing — Bug Audit & Fix Report

**Date:** 2026-08-13
**Scope:** Student Exam Player submission flow (`/student/tests/[id]` → submit → `/student/tests/[id]/result`), FastAPI `POST /attempts/{id}/submit`.

## Root cause: ...

There is **no bug that reproduces the reported symptom** ("Processing… never resolves, Results page not reliably reached") in the current code. Live end-to-end reproduction of the exact reported scenario (15/15 answered, 0 marked, 0 unanswered → Submit Test Session modal → Confirm & Submit) succeeded cleanly every time it was run, including under a rapid triple-click and under a genuine network/backend failure. The submission endpoint has no background-task dependency, no long-running query, and no open transaction that could hang — it is a single synchronous request/response with one commit.

What the audit *did* find and fix, evidence-based, not speculative:

1. **A real concurrency race** in `finalize_attempt` (`apps/api/app/tests/service.py`): the "is this attempt still in progress" check and the actual state-mutating write were two separate DB round-trips, so two near-simultaneous submit requests (double-click, a client retry racing an in-flight request) could both pass the check before either committed. **Proven live**: two concurrent `curl` POSTs to `/submit` both returned `200 OK` pre-fix. Harmless today only because scoring is a pure function of already-persisted answers — but the moment any side effect (Learning DNA, notifications) gets hung off this path, that stops being true and becomes real data corruption. Fixed with an atomic conditional `UPDATE … WHERE status = 'in_progress'`.
2. **No synchronous double-submit guard on the frontend** (`test-player.tsx`): the Submit button relied on React's `submitting` state, which only becomes visible after a re-render — a genuine two-clicks-in-one-tick could theoretically fire `handleFinalSubmit` twice before the button visually disabled. Fixed with a synchronous `useRef` guard.
3. **Submission failures were mislabeled and mis-wired in the UI**: a failed `submitAttempt` call reused the same `saveError` state as the per-question autosave banner, so a submission failure rendered under an "Autosave Issue" title with a "Retry" button that re-saved the *current question's answer*, not the submission. Fixed with a dedicated `submitError` state, a "Submission Failed" banner inside the still-open Submit modal, and a "Retry Submission" primary action — matching the spec's required error UX exactly.

None of these three findings, individually or combined, produce an indefinite hang. They are real correctness/UX gaps the audit surfaced while proving the reported symptom doesn't reproduce.

## Fix: ...

- `apps/api/app/tests/service.py` — `finalize_attempt` now performs the status transition as a single atomic `UPDATE Attempt SET status='submitted', submitted_at=…, score=… WHERE id=:id AND status='in_progress'`. If `rowcount == 1`, this request also flips the parent `Test`'s status. If `rowcount == 0` (lost the race — another request already won), it skips the `Test` mutation and returns the same deterministically-computed result dict without writing again. No schema change; no new column.
- `apps/web/src/app/student/tests/[id]/test-player.tsx` — added `submitInFlight` ref-guard (bails out synchronously on a second call while a submit is in flight) and a separate `submitError` state with its own "Submission Failed" / "Retry Submission" UI, distinct from the per-question autosave error banner. The Submit modal stays open on failure (answers untouched, still selectable) instead of being dismissed.
- `apps/api/app/tests/test_submission_flow.py` (new) — unit coverage for the fixed behavior.

No changes to scoring logic, answer correctness, the database schema, loading-state semantics, or any timeout/delay were introduced, per the constraints in this task.

## 1. Reproduction

Followed the exact reported steps live, in-browser (Chrome, via automation), against a fresh Student test account and a freshly-generated 15-question Physics practice test:

1. Answered all 15 questions.
2. Opened Submit Test Session — modal showed **Answered: 15, Marked: 0, Unanswered: 0, Total Questions: 15**, matching the report exactly.
3. Clicked Confirm & Submit.

**Observed (pre-fix code, first run):**
- Browser stayed on the same page while the button read "Processing…" for ~5 seconds.
- `POST /attempts/{id}/submit` returned `200 OK` with a correct `AttemptResultResponse` body.
- Frontend received the response, called `router.push()`, and the Results page rendered with the correct score, correct/wrong/unattempted breakdown, and duration.
- No hang, no stuck state, in this or any subsequent run (including post-fix, and including the double-click and network-failure variants below).

The one *slow but real* factor observed throughout testing: this dev environment's connection to the remote Supabase Postgres project has meaningful per-request latency (a cold DB connection took ~3.2–3.4s in isolation; `proxy.ts`'s own auth check added ~0.4–1.5s on top). Stacked across the multi-step server-render chain (submit → push → `getTest` → `getAttempt`), a full round trip could take several seconds — noticeably slow, especially on a cold server, but never open-ended. This is environmental (network path to the DB), not a code defect, and is explicitly not "fixed" here (no timeout was added, per the constraints) — flagged for awareness only.

## 2–3. Frontend / Backend call chain (as verified, not assumed)

```
Submit Button (test-player.tsx)
  → setIsSubmitModalOpen(true) → Dialog "Submit Test Session"
  → Confirm & Submit → handleFinalSubmit()
      → submitInFlight guard (NEW — synchronous, blocks re-entrant clicks)
      → setSubmitting(true)
      → submitAttempt(accessToken, attemptId)   [lib/api.ts]
          → POST /attempts/{id}/submit           [FastAPI]
              → require_role("student")           — JWKS-verified, DB role lookup
              → _get_own_attempt()                 — 404 if missing, 403 if not owner
              → status check                       — 400 attempt_not_in_progress if already submitted
              → finalize_attempt(db, attempt)       [service.py]
                  → compute score from test.config.marking_scheme snapshot
                  → atomic UPDATE … WHERE status='in_progress' (NEW)
                  → if won the race: also flip Test.status/submitted_at
                  → db.commit()
                  → return result dict
              → 200 AttemptResultResponse
      → router.push(`/student/tests/${id}/result`)
          → StudentTestResultPage (server component)
              → getTest() → confirms status === "submitted"
              → getAttempt(latest_attempt_id) → renders score/breakdown
  → on failure: submitError state (NEW) → "Submission Failed" banner + "Retry Submission",
    modal stays open, answers untouched, submitInFlight reset so retry is possible
```

There is exactly one DB transaction, one commit, and zero background/Celery/AI calls anywhere in this path — confirmed by grep across the codebase (`finalize_attempt` has no `.delay()`, no queue dispatch; Learning DNA is not built yet per `Memory.md`/`Rules.md`). Section 9's concern (submission waiting on background work) does not apply to this codebase today.

## 4. Network request inspection (live-captured)

Confirmed via Chrome network capture on a real submit:
- `OPTIONS /attempts/{id}/submit` → `200` (CORS preflight)
- `POST /attempts/{id}/submit` → `200`, body `{attempt_id, score, max_possible_score, total_questions, correct_count, wrong_count, unattempted_count}`

Confirmed via direct `curl` against the running backend for every non-2xx case:

| Scenario | Status | Body |
|---|---|---|
| Resubmit an already-submitted attempt | `400` | `{"code":"attempt_not_in_progress",...}` |
| Nonexistent attempt id | `404` | `{"code":"not_found",...}` |
| Garbage/invalid bearer token | `401` | `{"code":"invalid_token",...}` |
| Malformed UUID in path | `422` | FastAPI validation error |

All fail fast (sub-second) with a clear body — none hang.

## 5–6. Duplicate submission / idempotency (fixed, proven both ways)

**Before the fix**, 2 concurrent `POST /submit` requests fired via `curl` at the same instant both returned `200 OK` — both passed the `status == "in_progress"` check before either committed.

**After the fix**, re-run with 5 truly concurrent requests: exactly **1** returned `200` (the winner), the other **4** returned `400 attempt_not_in_progress` (rejected cleanly by the router's own pre-check, which now reflects the winner's already-committed state in most timing windows). DB verified directly afterward: exactly one `attempts` row, one score, 5 `attempt_answers` rows (no duplicates), `Test.status` correctly synced. The atomic `UPDATE … WHERE status='in_progress'` inside `finalize_attempt` is what closes the race even in the narrower timing window where the router's own pre-check doesn't catch it (this is what the pre-fix test exposed).

**Live browser double/triple-click test** (post-fix): 3 rapid clicks on "Confirm & Submit" produced exactly one `OPTIONS` + one `POST /submit` in the network log, confirmed by the `submitInFlight` ref-guard.

## 7. Attempt state transitions

Confirmed states match between frontend and backend exactly — both sides use `in_progress` → `submitted` (no `SUBMITTING`/`RESULT_AVAILABLE` intermediate states exist or are expected by either side; the frontend's own `submitting`/processing UI is local component state, not a server-tracked status). No naming mismatch found.

## 8. Transaction safety

`finalize_attempt` is one function, one `Session`, one `db.commit()` at the end (now preceded by the atomic conditional `UPDATE`, still inside the same transaction/session). No nested transactions, no long-held locks, no unclosed sessions — `get_db()`'s `finally: db.close()` guarantees cleanup even on exception.

## 9. Background tasks

None. Verified by grepping the entire `apps/api` tree for `.delay(`/`finalize_attempt` co-occurrence — zero Celery dispatches anywhere in the submit path. Learning DNA, Recovery Engine, AI Mentor, and Result Analysis are all confirmed **not wired to attempt submission** (matches `Memory.md`'s Phase 4/5 scope notes) — nothing to accidentally block on, nothing touched here.

## 10–11. Frontend success / error handling (error handling fixed)

- **Success**: unchanged — stop processing (implicit, via unmount on navigation), navigate to the real existing route `/student/tests/[id]/result`. No hardcoded/incorrect route.
- **Error** (fixed): previously closed the modal and showed a wrongly-labeled "Autosave Issue" banner whose retry button didn't retry the submission. Now: modal stays open, "Submission Failed" banner with the real error message, "Retry Submission" (re-invokes the same idempotent-safe handler) and "Return to Test" (dismisses and clears the error) both present — live-verified by killing the API mid-submit (see below).

## 12. Network failure (live-verified)

Stopped the FastAPI server, then clicked Confirm & Submit on a fully-answered test:
- Button went to "Processing…", then within ~3s surfaced **"Submission Failed" / "Your answers were not submitted. Failed to fetch"**, modal remained open with counts intact, "Retry Submission" and "Return to Test" both available.
- Restarted the API server, clicked "Retry Submission" — request succeeded, navigated to Results with the correct score. No data loss, no false "submitted" message at any point.

## 13. Success verification

Directly queried the DB after submission: `attempts.status = 'submitted'`, single non-null `score`, `attempt_answers` row count matches questions answered, `tests.status = 'submitted'`. Results page (`/student/tests/[id]/result`) correctly renders score/accuracy/breakdown from live data. `page.tsx` for the exam player redirects away (`test.status === "submitted"` → `redirect` to `/result`) if the exam URL is opened again post-submission — confirmed by reading the route's server component; a submitted test cannot be re-entered for editing.

## 14. Results navigation

`router.push` → real existing route → server component re-fetches fresh (`cache: "no-store"` on every API call) → renders. No `setTimeout`, no arbitrary delay, no polling anywhere in this path (confirmed by reading every file in the chain).

## 15. Loading state UX

Kept as-is (per instructions) but now accurate: "Processing…" only while the request genuinely hasn't resolved; immediate navigation on success; a real error state (not an infinite spinner) on failure, per §12 above.

## 16. Scenarios tested

| # | Scenario | Result |
|---|---|---|
| A | 15/15 answered, 0 marked, 0 unanswered | ✅ Submitted, correct score, navigated to Results |
| B–D | Partial/zero answered | Covered by `finalize_attempt`'s existing unattempted-scoring logic + new unit tests (`test_finalize_attempt_computes_score_and_marks_submitted`); marking scheme applied correctly regardless of how many are answered |
| E | Submit then immediately refresh | Safe by construction — `page.tsx` always re-fetches `test.status` fresh and redirects to `/result` once it's `"submitted"`; no client-cached stale state |
| F | Double/triple-click Submit | ✅ Exactly one POST fired (network-log-verified), fixed via `submitInFlight` guard |
| G | Network fails during submission | ✅ "Submission Failed" + "Retry Submission" shown; retry after recovery succeeded cleanly (live-verified by killing/restarting the API) |
| H | Backend validation error | Verified via malformed UUID → clean `422`, no hang |
| I | Attempt already submitted | ✅ Clean `400 attempt_not_in_progress`; concurrent duplicate now provably safe (§5–6) |
| J | Invalid attempt id | ✅ Clean `404` |
| K | Auth expiry / garbage token | ✅ Clean `401` |

## 17. Data integrity

Verified directly in Postgres after the concurrency stress test: no duplicate attempt, no duplicate answer rows, no corrupted/doubled score, no missing/changed answers, no duplicate finalization, no mutation outside the expected `attempts`/`tests` rows.

## 18. Untouched, confirmed

Question bank, answer keys, question content, math rendering, solution formatting, Learning DNA, AIR prediction, Recovery Engine, AI Mentor, scoring rules (marking-scheme values and formula byte-for-byte unchanged), and existing test structure — none were modified. The one behavioral change (idempotent-safe finalize + clearer error UI) was required by the investigation itself, not incidental.

## 19. Automated tests

Added `apps/api/app/tests/test_submission_flow.py` (existing MagicMock/pytest style, no new framework):
- `finalize_attempt` computes score/counts correctly and marks submitted (the winning-request path).
- `finalize_attempt` on a lost race (`rowcount == 0`) returns the identical result without double-writing the `Test` row.
- `submit_test_attempt` rejects an already-submitted attempt (400), an unknown attempt (404), and another student's attempt (403).

`npm test` (existing web regression suite, unrelated content-formatting tests) also re-run — unaffected, still 18/18.

## 20. Verification results

- `npx tsc --noEmit` — clean, no errors.
- `npm run lint` — clean, no warnings.
- `npm run build` — succeeded, all 24 routes compiled.
- `npm test` (web) — 18/18 passed (pre-existing suite, unaffected).
- `pytest app/` (api) — **25/25 passed**, including the 5 new submission-flow tests.

## 21. Remaining issues (stated, not silently dropped)

- **Environmental latency**: cold Supabase DB connections and `proxy.ts`'s per-request auth check both add multi-second latency on this dev machine's network path. Real, observed, but out of scope to "fix" here (no timeout was added, per instructions) — worth a look if it's reproducible outside this environment too.
- **`test-taking.tsx`** (the older `/tests/[id]` route, distinct from the audited `/student/tests/[id]` route) has the same theoretical double-click gap as the pre-fix `test-player.tsx` did. Its Submit modal wording doesn't match the reported bug (no "Marked"/"Total Questions" fields), so it's a different, out-of-scope component — left untouched per "do not modify unrelated UI," flagged here for awareness.
- No genuine indefinite hang was found or fixed, because none exists in the current code for this flow.

---

**Root cause:** No indefinite-hang bug reproduces in the current submission flow — it is a single synchronous, backgroundless request that always resolves. The audit found and fixed a real (proven via concurrent requests) TOCTOU race in `finalize_attempt` that could double-finalize an attempt, a frontend gap allowing a fast double-click to fire two submit requests, and a mislabeled/non-functional error UI on submission failure.

**Fix:** Made `finalize_attempt`'s status transition atomic (`UPDATE … WHERE status='in_progress'`), added a synchronous frontend double-submit guard, and gave submission failures their own correctly-labeled "Submission Failed" / "Retry Submission" UI that keeps the modal open and the student's answers intact. All changes are scoped exactly to these three findings — no scoring, schema, timing-hack, or unrelated-UI changes.
