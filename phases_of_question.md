# ConceptDNA — Question, Milestone, Bookmark & Personalization Phases

This is a second, separate phase track from `Phase-Prompts.md` (which covers homepage/payment/
dashboard/timer/PDF). This track implements the core learning-loop rules: no question
duplication, personalized question selection, the milestone unlock system, real bookmarks, and
Achievements built on real milestone data.

How to use this file: same pattern as `Phase-Prompts.md` — paste one phase block into Claude Code
at a time, review its report, test it yourself, then move to the next. Don't paste two phases in
one message. It's fine to run this track after or interleaved with the other one, but Phase 1
below should explicitly check for overlap with the original Phase 0 audit (e.g. `recovery_engine`/
`air_prediction` may already compute some of the performance signals Phase 8 needs).

## Cross-Cutting Rules (apply to every phase below, in addition to CLAUDE.md)
- This is ONE connected learning platform, not isolated pages: Practice → Performance →
  Personalization → Test → Milestone → Achievement → Next Practice all read and write the same
  underlying student performance data. Don't build any of these as a silo.
- Audit existing schema/APIs before changing anything (see Phase 1). Extend existing
  models/endpoints where a suitable one already exists rather than duplicating them.
- Every bookmark and milestone API must authenticate the student server-side using the existing
  auth/session mechanism — never trust a client-supplied user ID. A locked milestone's API must
  reject direct calls even if the frontend is bypassed.
- No fake data, ever: no hardcoded achievement cards, no hardcoded milestone completion, no
  hardcoded/faked bookmark data, no frontend-only auto-unlock, no duplicate question records
  created just to make the UI look populated.
- Question uniqueness is enforced at the selection/generation layer — never by deleting duplicate
  question records.
- Preserve existing functionality: Home, Tests, Practice, Performance, Progress, Mistake Book,
  Bookmarks, Achievements, My Plan, Test Reports, Solutions, PDF reports, authentication. Don't
  rewrite unrelated components.
- Follow CLAUDE.md's one-phase-at-a-time rule: implement only the phase below, report what
  changed, run build/typecheck/lint/tests, give a manual test checklist, then stop.

---

## PHASE 1 — Audit Architecture

```
Read CLAUDE.md and the cross-cutting rules at the top of phases_of_question.md before doing
anything else.

This is PHASE 1 of the question/milestone/bookmark/personalization work: audit only. Do NOT
write or modify any feature code in this phase.

ConceptDNA's core learning loop is meant to be: Practice → Analyze → Personalize → Test → Clear
→ Unlock → Improve → Repeat, continuously adapting to each student's actual performance (past
scores, correct/incorrect answers, weak/strong concepts, difficulty performance, accuracy, time
taken, subject/chapter performance, improvement over time, milestone performance).

Inspect the existing codebase and report on:
1. Existing test/session schema
2. Existing question schema
3. Existing answer/attempt schema
4. Existing bookmark schema, if any (the Bookmarks page currently shows "No bookmarked questions
   yet" even though bookmarking is supposed to work during tests/review — find the actual root
   cause: no backend model at all? a model that exists but nothing writes to it? frontend not
   calling a real API?)
5. Existing achievement schema (the Achievements page currently always says "No achievements
   unlocked yet" and points to "Complete your first Diagnostic Test..." — find the actual root
   cause the same way)
6. Existing milestone configuration, if any — does "milestone" exist in the schema at all yet?
7. Test-type definitions — does the codebase already distinguish Diagnostic / Practice / Mock /
   Official Milestone Test, or are these currently conflated?
8. Existing authentication/user model — how is the authenticated student identified server-side
   today? Reuse this; don't invent a new mechanism.
9. Progress data model
10. Existing AI/question-generation or question-selection logic — does anything today avoid
    repeating questions a student has already seen?

Deliver a short architecture diagnosis: what already exists and can be reused, what's missing,
what's actually broken (with root causes, not guesses), what DB changes will be needed for
bookmarks / milestone state+config / question exposure history, and whether any of this overlaps
with or duplicates what the original Phase 0 audit already found (test engine, analytics,
recovery_engine, air_prediction) — call it out explicitly if so.

Do not modify any code in this phase. Stop after delivering the diagnosis and wait for me to say
"START PHASE 2".
```

---

## PHASE 2 — Bookmark Persistence & Retrieval

```
Read CLAUDE.md and the cross-cutting rules before starting.

This is PHASE 2: bookmark persistence and retrieval only — not the UI/toggle behavior yet
(that's Phase 3).

Bookmarks are question-level data and must live in the database, never only in React state,
localStorage, sessionStorage, or frontend memory. If a bookmark model already exists (per your
Phase 1 audit), use and extend it; if not, create an appropriate persistent model.

A bookmark record must include: student/user ID (from server-side auth — never a
client-provided userId), question ID, created timestamp, and optionally a source/test/session ID
and subject/topic metadata if already available on the question.

Enforce uniqueness — prefer a unique constraint on (userId, questionId) if compatible with the
existing schema. The operation must be idempotent/toggle: bookmark → create; click again →
remove.

Security: every bookmark API (create/remove/list) must verify the authenticated student
server-side and only ever act on that student's own bookmarks.

Build the API surface (create, toggle/remove, list-for-student) that Phase 3 will consume,
reusing an existing endpoint if a suitable one already exists rather than creating a duplicate.

Tell me the files/endpoints/models you plan to touch and why, then implement, then show me the
key changes.

Manual test checklist:
- [ ] Creating a bookmark persists a real row in the database
- [ ] Calling create twice for the same (student, question) toggles/removes rather than
      duplicating
- [ ] Listing bookmarks for a student returns only that student's own bookmarks
- [ ] Attempting to access another student's bookmarks is rejected server-side
- [ ] Data survives a server restart — not just in-memory

Stop and wait for my confirmation before Phase 3.
```

---

## PHASE 3 — Bookmark UI/Toggle Across Test & Solutions

```
Read CLAUDE.md and the cross-cutting rules before starting.

This is PHASE 3: wire the Phase 2 bookmark API into the UI everywhere a student should be able
to bookmark a question — during a test, during test review, while viewing solutions, and while
practicing if the existing UI supports it.

- Clicking the bookmark icon marks the question BOOKMARKED; clicking again removes it.
- State must persist across refresh and across logout/login — it must come from the backend, not
  a one-time local-state set.
- Use optimistic UI updates only where safe: click → optimistic update → API call → confirmed
  persistence → rollback the UI if the request fails. After any refresh, fetch real bookmark
  state from the backend — never assume frontend state is authoritative.

Fix the Bookmarks page: replace the always-empty state with real data. For each bookmark show
the question, subject, chapter/topic if available, difficulty, bookmarked date, source/test if
available, and actions: View Question, Practice Similar, Remove Bookmark. Reuse existing question
data rather than duplicating full question objects into the bookmark table unless there's a
strong reason.

If "Practice Similar" exists or is easy to add here, it must select a related but unseen
question — not just re-serve the same bookmarked question (this anticipates Phase 7's
no-duplication rule).

Empty state: keep it, but make it accurate — "No bookmarked questions yet" plus a short
explanation of how to create one; switch to real questions the moment bookmarks exist.

Tell me the files you plan to touch and why, then implement, then show me the key changes.

Manual test checklist:
- [ ] Open a test, bookmark Question A, refresh — still bookmarked
- [ ] Submit the test, open Bookmarks — Question A appears with correct details
- [ ] Open Question A, remove the bookmark, refresh — it's gone
- [ ] Log in as a different student — Question A is NOT bookmarked for them
- [ ] Bookmark icon is reachable from test-taking, test review, and solution view (wherever the
      existing UI supports it)
- [ ] Empty state only shows when there are genuinely zero bookmarks

Stop and wait for my confirmation before Phase 4.
```

---

## PHASE 4 — Milestone State & Server-Side Unlock Enforcement

```
Read CLAUDE.md and the cross-cutting rules before starting.

This is PHASE 4 — the milestone system. Do not conflate this with Diagnostic, Practice, or Mock
tests — those are separate test types with their own scoring/timing/eligibility/purpose. Only
Official Milestone Tests follow the rules below.

Model: sequential milestones (Milestone 1 → 2 → 3 → 4 → ...). Milestone N+1 stays locked until
Milestone N is cleared. This must be enforced server-side — a student must not reach a locked
milestone by changing a URL, calling its API directly, refreshing, or manipulating frontend
state.

Passing criteria: total marks = 720. Score >= 500 → PASS → next milestone unlocks. Score < 500 →
NOT CLEARED → next milestone stays locked; the student can keep practicing and retry the
milestone under existing test-attempt rules. The backend is the sole authority on pass/fail and
unlock state — never the frontend.

Practice must remain fully open regardless of milestone state — never lock Practice behind
milestone progression.

Use existing milestone metadata/configuration if the codebase already has any (per your Phase 1
audit) rather than hardcoding milestone names or counts.

Compute and expose (for Phase 5 to consume): current milestone, completed milestones, cleared
milestones, failed/not-cleared milestones, next unlockable milestone, locked milestones, score
per milestone, completion date, attempts if applicable.

Tell me the files/models/endpoints you plan to touch and why, then implement, then show me the
key changes.

Manual test checklist:
- [ ] Student with Milestone 1 available scores below 500 — Milestone 2 stays locked
- [ ] Practice remains fully accessible regardless
- [ ] Student retries Milestone 1, scores 500+ — Milestone 2 unlocks
- [ ] Direct API call to Milestone 2 before passing Milestone 1 is rejected server-side
- [ ] Diagnostic and Mock tests are unaffected by milestone locking logic

Stop and wait for my confirmation before Phase 5.
```

---

## PHASE 5 — Achievements Built on Real Milestone State

```
Read CLAUDE.md and the cross-cutting rules before starting.

This is PHASE 5 — Achievements only, built strictly on Phase 4's real milestone data. Do not
create fake achievements.

Replace the current Achievements page (always "No achievements unlocked yet" / "Complete your
first Diagnostic Test...") with a real milestone journey view, e.g.:

Milestone 1 — [config name] — CLEARED — 512/720 — Completed [date]
Milestone 2 — [config name] — LOCKED — Requires Milestone 1 ≥ 500
Milestone 3 — [config name] — LOCKED — Requires Milestone 2
...

Milestone names should come from existing product configuration if available — don't hardcode
arbitrary names if the backend already has milestone metadata.

Empty state: if a student genuinely has no milestone data yet, show "Your milestone journey
starts here" rather than pointing them at a Diagnostic Test — unless Diagnostic is actually a
required prerequisite in the current progression logic (check Phase 1/4's findings before
deciding).

Tell me the files you plan to touch and why, then implement, then show me the key changes.

Manual test checklist:
- [ ] A student with a cleared Milestone 1 and locked Milestone 2 sees exactly that, with correct
      score and date
- [ ] A student who failed Milestone 1 sees NOT CLEARED with their actual score, Milestone 2
      still locked
- [ ] A brand-new student sees the accurate starting state, not a hardcoded prompt
- [ ] Cross-check a couple of different students' actual data against what's displayed — nothing
      is hardcoded

Stop and wait for my confirmation before Phase 6.
```

---

## PHASE 6 — Verify Progress & Performance Consume Real Data

```
Read CLAUDE.md and the cross-cutting rules before starting.

This is PHASE 6 — verification and targeted fixes, not a rebuild. Confirm the Progress and
Performance pages (and anything else reading test-attempt data) correctly follow: Test Attempt →
Evaluation → Persist Result → Performance Analytics → AI Student Profile → Personalized Practice
→ Milestone Readiness.

Check and fix:
- Whether Progress/Performance already reflect the milestone data from Phase 4 where relevant
- Whether either page still shows stale, hardcoded, or frontend-only data that should now come
  from the backend
- That nothing here was broken by the bookmark or milestone work in Phases 2-5

Do not rewrite these pages — this is a verification-and-fix pass (CLAUDE.md's
no-over-engineering rule applies).

Tell me what you found and what, if anything, you plan to change, then implement, then show me
the key changes.

Manual test checklist:
- [ ] Progress and Performance pages load without errors for a student with real milestone and
      bookmark data
- [ ] No regressions vs. pre-Phase-2 behavior
- [ ] Any milestone-related figures shown here match the real state from Phase 4/5

Stop and wait for my confirmation before Phase 7.
```

---

## PHASE 7 — Question Uniqueness / Exposure Tracking

```
Read CLAUDE.md and the cross-cutting rules before starting.

This is PHASE 7. A question must not unnecessarily reappear for the same student across the same
test, different tests, Practice, personalized sets, or AI-recommended sets — unless there's an
explicitly defined learning/revision reason to repeat it (e.g. a deliberate "review a
missed/bookmarked question" flow).

Do NOT solve this by deleting duplicate question records. Enforce uniqueness at the question
SELECTION/GENERATION layer: track student → question exposure history and exclude already-seen
questions from new selections by default.

Bookmarking a question does not mean it should be repeatedly served — bookmark state and
exposure history are separate concepts. A question can be Seen=yes, Bookmarked=yes,
Answered=incorrect, and still shouldn't be resurfaced just because it's bookmarked.

Tell me the files/models you plan to touch and why, then implement, then show me the key changes.

Manual test checklist:
- [ ] Attempt a question, note its ID
- [ ] Start another test/practice session on the same topic — confirm it's not unnecessarily
      selected again
- [ ] Practice a topic repeatedly — confirm previously exposed questions are excluded where the
      rule applies
- [ ] Confirm a deliberate revision/repeat path, if one exists, still works as an explicit
      exception rather than a loophole

Stop and wait for my confirmation before Phase 8.
```

---

## PHASE 8 — Personalization Consumes Performance Signals

```
Read CLAUDE.md and the cross-cutting rules before starting.

This is PHASE 8, the final phase of this track. Verify — and wire up where missing — that the
question-selection/practice engine actually consumes real performance signals: previous test
scores, accuracy, incorrect answers, weak concepts, strong concepts, subject performance, chapter
performance, difficulty performance, time taken, progress, recent mistakes, and question exposure
history (from Phase 7).

Target behavior: a student weak in a specific topic (e.g. Physics → Mechanics → Laws of Motion)
should see increased relevance of questions from that area; a student consistently strong in a
concept should stop getting beginner-level questions from it. The system should dynamically
balance weak-topic reinforcement, concept coverage, difficulty progression, revision, new
questions, and exam readiness — never one hardcoded fixed sequence.

Also confirm (data only, not a feature) that the analytics layer can query, per student: highest
scores, consistent performance, fastest improvement, highest accuracy, milestones cleared, time
efficiency, subject-wise excellence, and overall trend — groundwork for future Top Performer
tracking. Do not build a leaderboard now; just confirm the data is persisted and queryable.

Tell me the files/services you plan to touch and why, then implement, then show me the key
changes.

Manual test checklist:
- [ ] A student with a demonstrated weak topic sees a noticeably higher share of questions from
      that topic in their next Practice/personalized set
- [ ] A student strong in a concept stops getting beginner-level questions from it
- [ ] Two students with different performance histories get different personalized sets, not the
      same fixed sequence
- [ ] A query for "top performer" style aggregates (no UI needed) returns correct data for a few
      test students

After this phase, give me the full closing summary: root cause of the original Bookmark and
Achievements issues, all DB/API/frontend changes across Phases 2-8, how bookmark persistence
works, how milestone unlocking works, how Achievements now reflects real progression, how
question uniqueness is enforced, how personalization consumes performance signals, and any
remaining limitations.

Stop after that summary.
```
