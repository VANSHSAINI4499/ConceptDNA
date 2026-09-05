# ConceptDNA — Admin Panel Completion Plan (Build Spec for Claude Code)

**This is an implementation task, not a documentation task.**
Your job is to make every option in the admin sidebar actually work — real pages, real APIs, real
database tables, real permissions. You write code. You do not write essays about code.

**Repo:** `conceptdna/` monorepo — `apps/web` (Next.js + TS + Tailwind), `apps/api` (FastAPI +
SQLAlchemy + PostgreSQL/Supabase), `infra/migrations`.

**End state:** all 36 sidebar options load a working page, backed by real endpoints and real tables,
with no mock arrays, no dead links, no unhandled errors, and no broken student-facing features.

---

## 0. OPERATING RULES

1. **Build, don't narrate.** Per module, output at most 3 lines to me: what you built, what endpoint
   it hit, what's left. Everything else goes into code and into `docs/ADMIN_BUILD_LOG.md`.
2. **Follow the patterns already in this repo.** Before writing a new page, open an existing working
   admin page and copy its structure, imports, API-client usage, and styling. Before writing a new
   router, open an existing router. Do not introduce new libraries, new state managers, new styling
   systems, or a second API-calling convention.
3. **Never break what works.** Do not refactor, rename, or "clean up" working code as a side quest.
   If a working module needs a change to unblock you, make the smallest possible change.
4. **Never delete student-facing features or data.** The platform has real student accounts with real
   test history. Retirement is done via the existing `is_retired` soft flag, never `DELETE`.
5. **Schema changes always get a migration** in `infra/migrations`. Model and migration must match.
   Never edit an already-applied migration; add a new one.
6. **No mock data in shipped code.** If a page cannot be backed by a real query yet, build the real
   endpoint. If the data genuinely does not exist yet, render an honest empty state — never a fake array.
7. **Every new endpoint is permission-gated** with the repo's existing admin dependency. UI hiding is
   not security. If the dependency doesn't exist yet, Phase 2 creates it.
8. **Stop and ask me** before: adding a paid third-party service, changing the pricing/plan model,
   changing the question-bank canonical structure, changing auth, or deleting any table. Ask in one
   short question, then wait.
9. **Verify before moving on.** After each phase: typecheck/build the frontend, start the API, hit
   the new endpoints, load the new pages. A phase is not done because the file exists — it is done
   when the page renders real data end to end.
10. **Commit per phase**: `feat(admin): phase N — <section> modules functional`.

### Project facts you must respect

- Roles for MVP are **student and admin only**. There is no mentor or super-admin tier.
- The question bank is canonically organized by **standard + subject**. `question_number` is the
  deterministic mapping key between a question paper and its answer key. `milestone` is source/audit
  metadata **only** — never a primary organizing dimension.
- The old ~1,814-question bank is **soft-retired via `is_retired`**, not deleted. Every read path in
  the admin question bank must filter it correctly (default: hide retired, with a toggle to show).
- Payments are in scope for this build.

---

## 1. THE 36 MODULES

```
OVERVIEW       1. Dashboard              2. Analytics
STUDENTS       3. Students               4. Consent Review      5. Batches         6. Enrollments
CONTENT        7. Study Material         8. Subjects            9. Chapters
TESTS         10. Test Library          11. Create Test        12. Live Tests     13. Test Analytics
QUESTIONS     14. Question Bank         15. Question Paper + Answer Key
              16. AI Question Studio    17. Review Queue       18. Question Analytics
              19. Uploads               20. Bulk Approve       21. Integrity Review
              22. Failed Jobs
INTELLIGENCE  23. AI Analysis           24. Adaptive Engine    25. Recommendations
COMMUNICATION 26. Notifications         27. Announcements      28. Support Tickets
BUSINESS      29. Subscriptions         30. Payments           31. Coupons
SYSTEM        32. Admin Users           33. Roles & Permissions 34. Audit Logs
              35. System Health         36. Settings
```

---

## 2. HOW TO BUILD ONE MODULE

This is the loop. Repeat it for every module. Do not deviate.

**Step 1 — Check what exists (10 minutes max, no write-up).**
Open the sidebar entry's route file, the endpoints it calls, and the models involved. Decide one of:
`WORKS` / `PARTIAL` / `MISSING`. Write that one word in the build log. Move on.

**Step 2 — Build bottom-up.**
1. **Model + migration** — if a needed table/column doesn't exist, add the SQLAlchemy model and a
   migration. Include `created_at`, `updated_at`, and FKs with correct cascade behaviour.
2. **Endpoint** — add to the correct existing router (or create one and register it in the app
   entrypoint). Include: pagination, filtering, sorting, Pydantic request/response schemas,
   404/403/422 handling, and the admin auth dependency.
3. **Frontend page** — the real page at the sidebar's `href`, using the repo's API client. Must have
   loading state, error state, empty state, and real data.
4. **Actions** — create/edit/delete/approve buttons must call real endpoints and refresh the view.
5. **Audit log** — any state-changing admin action writes an audit entry (see Phase 2).

**Step 3 — Verify.** Load the page. Perform each action. Confirm the DB row changed. Confirm a
non-admin gets 403 from the API directly, not just a hidden button.

**Step 4 — Log.** Append to `docs/ADMIN_BUILD_LOG.md`:
```
### <N>. <Module>  — ✅ done | 🟡 partial
Route: <path> · Endpoints: <METHOD /path, …> · Tables: <…>
Built: <one line> · Left: <one line or "none">
```

**Definition of done for every module:** page loads without console errors · data comes from the DB ·
every visible button does something real or is not rendered · API is permission-gated · schema
changes have migrations · frontend build passes.

---

## 3. PHASES

Work in this order. Later phases depend on earlier ones. Do not jump ahead.

---

### PHASE 0 — Baseline (no feature work)

- Get frontend and backend running locally. Fix anything that blocks startup.
- Run the frontend typecheck/build and the API import; fix hard errors only.
- Create `docs/ADMIN_BUILD_LOG.md` with a status table listing all 36 modules and a
  `WORKS/PARTIAL/MISSING` column, filled in from a fast pass (Step 1 above, applied to all 36).
- Report to me: the counts, and any blocker that needs a decision from me.

**Done when:** both apps run, the 36-row status table exists.

---

### PHASE 1 — Sidebar & routing integrity

Make navigation trustworthy before building behind it.

- Every sidebar `href` must resolve to a real route file. Create stub-free real pages later; for now,
  ensure no 404s — any item whose module isn't built yet renders a proper "coming soon" page shell
  using the shared admin layout, not a crash.
- Fix active-state highlighting (exact/prefix matching bugs where `/admin/tests` also lights up for
  `/admin/test-analytics`).
- Ensure the admin route group is protected: unauthenticated → login, student role → 403 page.
- Remove duplicate or dead sidebar entries. Add any real admin route that exists but isn't listed.
- Make sidebar items permission-aware using a single helper (`canAccess(module)`), even if MVP has
  only one admin role — the helper is the seam for later.

**Done when:** clicking all 36 items never produces a 404 or a crash, and a student account cannot
reach `/admin/*`.

---

### PHASE 2 — Shared admin foundations

Build these once; every later phase consumes them. This is the phase that makes phases 3–11 fast.

**Backend**
- `require_admin` dependency (or extend the existing one) used by every admin route.
- Standard pagination/filter/sort query params + a shared response envelope
  (`{ items, total, page, page_size }`).
- Consistent error shape and exception handlers.
- `audit_logs` table + `log_admin_action(actor_id, action, entity_type, entity_id, metadata)` helper,
  called from every mutating admin endpoint from here on.

**Frontend**
- One API client used everywhere (base URL, auth header, error normalization).
- Reusable `AdminDataTable` (server-side pagination, sorting, column config, row actions,
  empty/loading/error states), `FilterBar`, `Modal`, `ConfirmDialog`, `Toast`, `PageHeader`.
- A single `useAdminQuery`-style data hook wrapping the client.

**Done when:** an existing working page is migrated to these primitives and still works.

---

### PHASE 3 — CONTENT (8. Subjects, 9. Chapters, 7. Study Material)

Built first because Tests and Questions depend on the subject/chapter hierarchy.

- **Subjects:** CRUD, tied to standard (11th/12th). Fields: name, standard, code, order, active.
- **Chapters:** CRUD under a subject, with ordering and weightage. Enforce the standard+subject
  hierarchy. Prevent deleting a chapter that has questions — soft-disable instead.
- **Study Material:** upload/link material (PDF/video/note) mapped to subject + chapter, with
  storage via the existing R2/Supabase path, publish/unpublish, and student visibility rules.

**Done when:** creating a subject → chapter → material chain works and appears in dependent dropdowns.

---

### PHASE 4 — STUDENTS (3. Students, 5. Batches, 6. Enrollments, 4. Consent Review)

- **Students:** searchable/filterable list, detail page (profile, enrollment, test history, activity),
  activate/deactivate, reset-password trigger. No hard delete.
- **Batches:** CRUD, assign/remove students, batch detail with roster and aggregate stats.
- **Enrollments:** enroll a student into a batch/plan, status lifecycle (pending/active/expired),
  bulk enroll, and the link to subscription state from Phase 9.
- **Consent Review:** consent records for minors — list pending, view submitted proof, approve/reject
  with reason, store reviewer + timestamp, and gate account activation on approval.
  **Ask me** if the consent policy/fields aren't already defined in the codebase.

**Done when:** a student can be created, enrolled into a batch, and shows up on the batch roster with
consistent counts on the dashboard.

---

### PHASE 5 — QUESTIONS pipeline part 1 (19. Uploads, 15. Question Paper + Answer Key, 16. AI Question Studio)

Treat these as one pipeline, not three unrelated pages.

- **Uploads:** upload question-paper PDF + answer-key PDF as a paired job. Store file refs, standard,
  subject, source metadata (including `milestone` as metadata only). Show job status list.
- **Extraction + mapping:** background job extracts questions, maps answers via `question_number`,
  classifies subject/chapter/difficulty. Persist per-question extraction confidence and errors.
- **AI Question Studio:** generate/edit questions with AI against a chosen standard+subject+chapter;
  edit stems, options, correct answer, solution, tags; save as draft into the review pipeline.

Define and persist an explicit question `status` enum:
`draft → extracted → pending_review → approved → published` plus `rejected`, `flagged`.
Every later page acts on a specific status. Write the enum once, in the model.

**Done when:** uploading the sample 11th-standard paper produces mapped questions in `pending_review`.

---

### PHASE 6 — QUESTIONS pipeline part 2 (17. Review Queue, 20. Bulk Approve, 21. Integrity Review, 22. Failed Jobs, 14. Question Bank, 18. Question Analytics)

- **Review Queue:** one-by-one review UI — approve, edit-and-approve, reject with reason, flag.
  Keyboard-fast. Filter by upload batch, subject, confidence.
- **Bulk Approve:** multi-select with filters (e.g. confidence above threshold, single subject),
  preview count, confirm, transactional bulk status update, audit-logged.
- **Integrity Review:** duplicate/near-duplicate detection, malformed questions (missing options,
  no correct answer, broken images), and questions flagged during review. Resolve or reject from here.
- **Failed Jobs:** list failed extraction/AI jobs with error message and payload, retry action,
  and dismiss.
- **Question Bank:** the canonical browser — filter by standard, subject, chapter, difficulty, status,
  tags. Respects `is_retired` (hidden by default, toggle to show). Edit, retire/unretire, view usage.
- **Question Analytics:** per-question stats — times served, accuracy, average time, discrimination,
  difficulty drift; and coverage gaps by chapter.

**Done when:** a question can travel upload → review → approve → appear in Question Bank → be picked
by test creation, and retired questions never leak into new tests.

---

### PHASE 7 — TESTS (11. Create Test, 10. Test Library, 12. Live Tests, 13. Test Analytics)

- **Create Test:** choose standard/subject/chapters → configure (type: practice/mock/diagnostic,
  question count, difficulty mix, marking scheme, duration, negative marking) → auto-select from the
  approved question bank or manually pick → preview → save as draft. Validate that enough approved,
  non-retired questions exist before allowing save.
- **Test Library:** list/filter all tests, duplicate, edit draft, publish, schedule, archive,
  assign to batches/students.
- **Live Tests:** currently-running and scheduled tests, live attempt counts, extend/close window,
  force-submit a stuck attempt.
- **Test Analytics:** per-test results — attempts, score distribution, topper list, per-question
  accuracy, chapter-wise performance, time analysis.

**Done when:** an admin-created test can be published, taken by a real student account, and its
results appear in Test Analytics.

---

### PHASE 8 — OVERVIEW (1. Dashboard, 2. Analytics)

Built after the data exists so the numbers are real.

- **Dashboard:** live KPI cards (students, active enrollments, tests published, attempts today,
  questions pending review, failed jobs, revenue this month), recent activity feed, quick actions.
  Every number from a real aggregate query — no constants.
- **Analytics:** platform trends over a date range — signups, activity, attempt volume, average
  scores, subject-wise performance, funnel (signup → enrollment → first test → repeat).

**Done when:** changing data in another module visibly changes the dashboard on refresh.

---

### PHASE 9 — BUSINESS (29. Subscriptions, 30. Payments, 31. Coupons)

- **Subscriptions:** plan definitions (name, price, duration, features/limits), student subscription
  records with status and expiry, manual grant/extend/cancel with reason.
- **Payments:** transaction list with gateway reference, status, amount, student; webhook handler
  with **server-side signature verification**; refund record; reconciliation view for pending/failed.
  **Ask me which gateway and confirm keys are configured before writing gateway calls.**
- **Coupons:** create codes (percent/flat, validity window, usage limit, per-student limit, plan
  restriction), server-side validation at checkout, redemption history.

**Non-negotiable:** discount and final price are computed and enforced **on the server**. Never trust
a client-supplied price or discount.

**Done when:** a real (sandbox) payment creates a subscription, which unlocks the matching enrollment.

---

### PHASE 10 — INTELLIGENCE (23. AI Analysis, 24. Adaptive Engine, 25. Recommendations)

These admin pages configure and inspect engines, not replace them. Wire to whatever student-side
logic already exists rather than duplicating it.

- **AI Analysis:** view generated performance analyses per student/test, regenerate for a student,
  inspect prompt/response metadata, cost and failure tracking.
- **Adaptive Engine:** the tunable config — difficulty step rules, mastery thresholds, weak-topic
  detection parameters, question-selection weights. Stored in DB, versioned, with a preview/simulate
  action against a sample student. If no engine exists yet, build the config + selection service and
  wire it into practice-test generation.
- **Recommendations:** view what the system recommends per student (weak chapters, next tests,
  revision items), the rules/weights behind it, and manual override/pin.

**Done when:** changing an Adaptive Engine parameter measurably changes a generated practice test.

---

### PHASE 11 — COMMUNICATION (26. Notifications, 27. Announcements, 28. Support Tickets)

- **Notifications:** templates, trigger events, send to student/batch/all, delivery log, read status.
- **Announcements:** create/schedule/publish banners or posts targeted by batch or plan, with
  start/end window; visible on the student dashboard.
- **Support Tickets:** student-raised tickets — list, filter by status/priority, detail thread,
  admin reply, assign, resolve/close, SLA timestamps.

**Done when:** an announcement created in admin appears for a targeted student, and a student ticket
reaches the admin queue and can be answered.

---

### PHASE 12 — SYSTEM (32. Admin Users, 33. Roles & Permissions, 34. Audit Logs, 35. System Health, 36. Settings)

- **Admin Users:** list, invite/create admin, activate/deactivate, reset password. Never hard-delete.
- **Roles & Permissions:** MVP is student + admin. Build a real `roles` + `permissions` +
  `role_permissions` schema and a working matrix UI, seeded with those two roles, so the
  `require_admin` dependency and `canAccess()` helper read from it. Do not ship a cosmetic matrix
  that changes nothing — if that's what exists now, replace it with the real one.
- **Audit Logs:** the read UI over the Phase 2 table — filter by actor, action, entity, date; detail
  view of the metadata diff.
- **System Health:** real checks — DB connectivity, migration head, storage reachability, background
  worker/queue depth, external AI API status, recent error rate. No fake green ticks.
- **Settings:** platform settings persisted in DB (branding, contact info, feature flags, default
  test config, AI model choice). Secrets stay in env and are shown masked, never editable from the UI.

**Done when:** every mutating admin action from phases 3–11 shows up in Audit Logs.

---

### PHASE 13 — End-to-end verification & hardening

Run these full paths against real accounts and fix what breaks:

1. Upload paper + key → extract → review → approve → publish → question in bank.
2. Create test from approved bank → publish → assign to batch → student takes it → submit →
   results → Test Analytics → AI Analysis → Recommendations updated.
3. Student signs up → consent (if minor) → checkout with coupon → payment webhook → subscription →
   enrollment active → dashboard reflects it.
4. Admin performs 10 different mutations → all 10 appear in Audit Logs with correct actor.
5. Authenticated student calls 10 admin endpoints directly → all return 403.
6. Retired questions never appear in any newly generated test.

Then: fix N+1 queries on list pages, add missing DB indexes on filtered/FK columns, ensure every list
endpoint is paginated, and confirm the frontend build passes with no type errors.

**Final report to me:** one table, 36 rows, module + status + route + endpoints + anything deferred.
Nothing longer.

---

## 4. IF YOU RUN OUT OF CONTEXT

Stop mid-phase, commit what compiles, update `docs/ADMIN_BUILD_LOG.md` with the exact next step, and
tell me: `Resume at Phase N, module <name>, next step: <one line>.`

---

## 5. START

Begin with **Phase 0**, then continue phase by phase without waiting for approval between phases —
except where a rule above says "ask me". Keep messages to me short; put the work in the code.
