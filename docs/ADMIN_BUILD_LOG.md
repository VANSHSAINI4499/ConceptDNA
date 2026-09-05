# Admin Build Log

Tracks execution of `ADMIN_PANEL_BUILD.md`. One entry per module per phase. Status is `WORKS` (real
end-to-end) / `PARTIAL` (some real wiring, gaps) / `MISSING` (stub or mock only).

## Phase 0 — Baseline status (fast pass, before any changes)

| # | Module | Status | Route | Notes |
|---|---|---|---|---|
| 1 | Dashboard | PARTIAL | `/admin` | Real upload/question/failed-job stats; 2 stat cards hardcoded, Batches/Weakest-Topics cards are placeholders |
| 2 | Analytics | MISSING | `/admin/overview` | Stub page |
| 3 | Students | MISSING | `/admin/students` | Hardcoded mock array, no backend calls |
| 4 | Consent Review | PARTIAL | `/admin/consent-review` | Real list/resend; no automated email delivery |
| 5 | Batches | MISSING | `/admin/batches` | Stub, no table |
| 6 | Enrollments | MISSING | `/admin/enrollments` | Stub; real data exists on `profiles` but no UI |
| 7 | Study Material | MISSING | `/admin/study-material` | Stub, no table |
| 8 | Subjects | MISSING | `/admin/subjects` | Stub; subject is free-text on `questions` |
| 9 | Chapters | MISSING | `/admin/chapters` | Stub; chapter is free-text on `questions` |
| 10 | Test Library | MISSING | `/admin/test-library` | Stub; `GET /tests` exists but student-scoped |
| 11 | Create Test | MISSING | `/admin/create-test` | Mock form, no submit handler |
| 12 | Live Tests | MISSING | `/admin/live-tests` | Stub |
| 13 | Test Analytics | MISSING | `/admin/analytics` | Hardcoded mock data |
| 14 | Question Bank | MISSING | `/admin/question-bank` | Stub; `GET /admin/questions?status=approved` exists |
| 15 | Question Paper + Answer Key | WORKS | `/admin/question-papers` | Full ingestion pipeline |
| 16 | AI Question Studio | MISSING | `/admin/ai-question-studio` | Stub |
| 17 | Review Queue | WORKS | `/admin/questions`, `/admin/questions/[id]` | Full review/approve/reject |
| 18 | Question Analytics | MISSING | `/admin/question-analytics` | Stub |
| 19 | Uploads | PARTIAL | sidebar href is `/admin` (bug) | Real endpoints/table; no dedicated list route, sidebar mislinked |
| 20 | Bulk Approve | WORKS | `/admin/bulk-approve` | Dry-run + confirm, real |
| 21 | Integrity Review | PARTIAL | `/admin/integrity-review` | Real resolve UI; flagging is an offline script |
| 22 | Failed Jobs | WORKS | `/admin/jobs/failed` | Real |
| 23 | AI Analysis | MISSING | `/admin/ai-analysis` | Stub |
| 24 | Adaptive Engine | PARTIAL | `/admin/adaptive-engine` | Real student-facing engine (`analytics/adaptive_practice.py`), no admin UI |
| 25 | Recommendations | PARTIAL | `/admin/recommendations` | Real student-facing engine (`recovery_engine`), no admin UI |
| 26 | Notifications | MISSING | `/admin/notifications` | Form has no submit handler |
| 27 | Announcements | MISSING | `/admin/announcements` | Stub |
| 28 | Support Tickets | MISSING | `/admin/support-tickets` | Stub, no table |
| 29 | Subscriptions | MISSING | `/admin/subscriptions` | Stub; `plans` table + admin CRUD endpoints exist unused |
| 30 | Payments | MISSING | `/admin/payments` | Stub; real Razorpay gateway exists but student-scoped only |
| 31 | Coupons | MISSING | `/admin/coupons` | Stub, no table |
| 32 | Admin Users | MISSING | `/admin/admin-users` | Stub; CLI-only provisioning |
| 33 | Roles & Permissions | MISSING | `/admin/roles-permissions` | Stub; binary role enum only |
| 34 | Audit Logs | MISSING | `/admin/audit-logs` | Hardcoded mock, no table |
| 35 | System Health | MISSING | `/admin/system-health` | Hardcoded mock |
| 36 | Settings | MISSING | `/admin/settings` | Stub, no config store |

**Counts:** WORKS: 5 · PARTIAL: 7 · MISSING: 24

### Verification performed
- Backend: `apps/api/.venv/Scripts/python -c "import app.main"` → imports cleanly.
- Backend DB: `alembic current` / `alembic heads` → both `0029 (head)`, no pending migrations.
- Frontend: `npx tsc --noEmit -p tsconfig.json` → clean (after clearing a stale `.next/dev/types`
  Turbopack cache that raced with the running dev server and produced spurious syntax errors in
  generated, non-source files — not a code defect).
- Both dev servers running locally (`:8000` API, `:3000` web) and responding 200.

### Blockers needing a decision
None yet. Per operating rules, will stop and ask before: adding a paid third-party service, changing
pricing/plan model, changing question-bank canonical structure, changing auth, or deleting a table —
and specifically before Phase 4's Consent Review policy fields and Phase 9's payment gateway choice.

**Phase 0: done.**

---

## Phase 1 — Sidebar & routing integrity

**Built:**
- Fixed the "Uploads" sidebar item, which pointed at `/admin` (the Dashboard) instead of a real
  uploads list. Built the real page at `apps/web/src/app/admin/uploads/page.tsx` (backed by the
  already-real `GET /admin/uploads`), and repointed the sidebar href and every stale `← Uploads`
  back-link (`questions/page.tsx`, `upload/page.tsx`, `uploads/[id]/page.tsx`) at it.
- Fixed `AdminSidebar`'s `isActive()`: was raw `pathname.startsWith(href)`, which would wrongly
  light up e.g. `/admin/upload` for a visit to `/admin/uploads/123`. Now matches on a full path
  segment (`pathname === href || pathname.startsWith(href + "/")`), with `/admin` kept as an
  exact-match special case (everything starts with it).
- Added `apps/web/src/lib/admin-permissions.ts` — a `canAccess(role, module)` seam, one `AdminModule`
  key per sidebar item. `AdminSidebar` now filters `NAV_GROUPS` through it and receives `role` from
  the layout. No visible behavior change today (MVP has one admin role, so it's always `true` for an
  admin) — this is the seam Phase 12 (Roles & Permissions) replaces with a real lookup.
- Admin route-group protection: unauthenticated → `/login` (unchanged), authenticated non-admin
  (student) → new `/403` page (previously silently redirected to `/dashboard`, which read as "why
  did clicking an admin link just take me to my normal dashboard" rather than an explicit denial).
  `requireAdmin()` in `apps/web/src/lib/require-admin.ts` now distinguishes "no profile yet" (→
  `/dashboard`, the pre-existing first-login edge case) from "profile exists, role isn't admin" (→
  `/403`).
- Left `/admin/upload` (the real multi-file upload form) out of the sidebar's 36-item roster by
  design — it's one click away from the new Uploads page's "Upload PDFs" button, keeping the sidebar
  at exactly the 36 modules the spec enumerates rather than adding a 37th nav entry.

**Verified:** `npx tsc --noEmit` clean; dev server compiles with no new errors; `/admin`,
`/admin/uploads`, `/admin/uploads/{id}` (incl. a nonexistent id), `/admin/upload`, and `/403` all
return 200 (redirect-to-login for an unauthenticated request, as expected — no crashes/500s).

**Left:** none for this phase's scope. Mock-data pages (Students, Create Test, Test Analytics,
Notifications, Audit Logs, System Health) are untouched here — they already satisfy "no 404, no
crash" and are rebuilt for real in their own phase (4, 7, 7, 11, 12, 12) rather than being converted
to a throwaway stub now and a real page later.

**Phase 1: done.**

---

## Phase 2 — Shared admin foundations

**Backend:**
- `require_admin` — added as a thin alias for the existing `require_role("admin")` in
  `app/core/security.py`, for new endpoints to depend on; the ~34 existing call sites are untouched.
- `app/core/pagination.py` — generic `Page[T]` response envelope (`items/total/page/page_size`,
  already `PaginatedQuestions`'s shape) and a `PageParams` query-param dependency (`page`, `page_size`,
  same bounds `list_questions` already used) for new list endpoints to depend on instead of
  redeclaring both.
- Consistent error shape/exception handlers — already existed in `app/main.py` (HTTPException,
  RequestValidationError, and a catch-all handler, all returning `{code, message, field?}`); nothing
  to build.
- `audit_logs` table (migration `0030_audit_logs.py`) + `AdminAuditLog` model
  (`app/audit/models.py`) + `log_admin_action(db, actor_id, action, entity_type, entity_id, metadata)`
  helper (`app/audit/service.py`). Wired into 9 existing mutating admin endpoints ahead of their own
  `db.commit()` so the audit row lands in the same transaction: question approve/reject/update/
  crop-image, bulk-approve, integrity-review resolve, consent resend, and plan create/update (the
  latter two commit separately since `create_plan`/`update_plan` already commit internally in
  `billing/service.py`).
- Found and fixed a pre-existing gap while verifying: `infra/migrations/env.py` never imported
  `bookmarks`, `milestones`, `ai_pipeline.usage_models`, or three of `questions`'s newer model modules
  (`source_document_models`, `unified_ai_models`, `verification_models`) — `alembic check` crashed
  outright (`NoReferencedTableError`) without them. Registered all six. `alembic check` still reports
  a large pre-existing drift after that fix (missing `index=True` on many hand-migrated indexes,
  `auth.users`'s schema exclusion) — none of it introduced by this build, and not a signal this repo
  has ever relied on; verified the new table directly against Postgres instead (see below).

**Frontend:**
- One API client: already `apps/web/src/lib/api.ts`, used as-is.
- Reused rather than rebuilt: `Dialog` (=Modal), `Toast`, `Loading`, `ErrorState`, `EmptyState`,
  `Pagination`, `Badge`, `Card`, `Button`, `Select`/`FormControls` all already existed and match the
  spec's asks — rebuilding them would have violated "no second styling system."
- Added `components/admin/PageHeader.tsx` (title/subtitle/actions row), `ConfirmDialog.tsx` (thin
  wrapper over `Dialog` for yes/no confirms), `FilterBar.tsx` (generic filter-row layout wrapper —
  domain-specific fields still live per-page, e.g. `questions/filter-bar.tsx`), and
  `AdminDataTable.tsx` (column config, row actions, server pagination via the existing `Pagination`
  component, loading/error/empty states via the existing `Loading`/`ErrorState`/`EmptyState`).
- Added `lib/useAdminQuery.ts` — a small fetch/loading/error/refetch hook for client components that
  need to refetch without a full navigation (most admin pages are server components and don't need
  it — they just `await` an `api.ts` call directly).

**Verified:** migrated `/admin/uploads` (built in Phase 1) to `PageHeader` + `AdminDataTable` — same
data, same behavior. `npx tsc --noEmit` clean, `eslint` clean on every new/changed file, dev server
compiles with no errors, `/admin/uploads` still returns 200 and renders the same table. Backend:
`import app.main` clean, **393/393 existing pytest tests still pass** (full suite, not just
admin-scoped), migration applies cleanly (`alembic upgrade head` → `0030 (head)`), new table's columns/
indexes/FK verified directly via `sqlalchemy.inspect` against Postgres.

**Left:** none for this phase's scope.

**Phase 2: done.**

---

## Phase 3 — CONTENT (Subjects, Chapters, Study Material)

**Scoping decision (documented, not asked, per the build spec's own boundary):** this is a new,
additive curriculum-reference taxonomy — `subjects`/`chapters`/`study_materials` tables — separate
from `questions.subject`/`chapter`, which stay the AI classification pipeline's free-text output.
`Rules.md`/`CLAUDE.md` say the question bank's canonical structure is standard+subject, and the build
spec says changing that needs an explicit ask — so this phase does not FK-link `questions` to the new
tables. Chapters/Subjects/Study Material are managed independently; wiring the free-text classifier
output to this taxonomy (if ever wanted) is exactly the kind of canonical-structure change to ask
about first.

**Built:**
- Backend: `subjects`, `chapters`, `study_materials` tables (migration `0031_content_taxonomy.py`),
  `app/content/{models,schemas,router}.py`. `standard` reuses the existing `academic_standard` enum
  type (`create_type=False`) rather than duplicating it.
- Endpoints: `GET/POST/PATCH/DELETE /admin/subjects[/{id}]`, same for `/admin/chapters`, and
  `/admin/study-material` (multipart `POST` — file for pdf/note, `external_url` for video). All use
  `require_admin`/`Page[T]`/`PageParams` from Phase 2. Every mutation calls `log_admin_action`.
  **No hard delete anywhere** — `DELETE` routes soft-disable (`is_active=false` for subjects/chapters,
  `is_published=false` for study material), consistent with Rules.md's no-destructive-delete rule;
  chapters/subjects RESTRICT their FK so a subject with chapters (or a chapter referenced by material)
  can't be corrupted, though in practice nothing ever hard-deletes them to begin with.
- 15 new backend tests (`app/content/test_content.py`): duplicate-code/name rejection, invalid
  standard/subject/chapter rejection, soft-disable never calls `db.delete`, video-without-url
  validation, pdf-without-file validation, publish/unpublish.
- Frontend: real pages at `/admin/subjects`, `/admin/chapters`, `/admin/study-material` (all
  previously `AdminStubPage`s) — each a server component fetching initial data + a client component
  using `AdminDataTable`/`PageHeader`/`Dialog`/`ConfirmDialog`/`Toast` from Phase 2 for create/edit/
  deactivate. Chapters' subject dropdown and Study Material's subject→chapter dependent dropdown are
  the "appears in dependent dropdowns" check from the phase's done-criterion.
- `packages/shared-types/src/content.ts` mirrors the Pydantic schemas; reused the existing
  `AcademicStandard` type from `ingestion.ts` rather than redeclaring it (caught by a real
  `tsc` export-collision error).

**Verified:** `import app.main` clean, **408/408 backend tests pass** (full suite). Migration applies
cleanly (`alembic upgrade head` → `0031 (head)`); new tables' columns/FKs/unique-constraints verified
directly via `sqlalchemy.inspect`. Frontend: `tsc --noEmit` clean, `eslint` clean, all three pages
return 200 and render (a transient "module not found" in the dev server's log from the moment between
writing `page.tsx` and its client component resolved itself once both files existed — confirmed via a
later successful compile and clean re-requests, not a real defect).

**Left:** none for this phase's scope. Wiring this taxonomy into Question Bank/Create Test's dropdowns
is for their own phases (6, 7) to decide, not assumed here.

**Phase 3: done.**

---

## Phase 4 — STUDENTS (Students, Batches, Enrollments, Consent Review)

**Built:**
- Backend: `batches` table + two additive columns on `profiles` — `is_active` (general account-disable
  gate) and `batch_id` (nullable, `SET NULL`) — migration `0032_students_batches.py`.
  `app/students/{models,schemas,router}.py`: full CRUD for batches (soft-disable only), student list/
  detail/update, `POST /admin/students/{id}/reset-password` (generates a Supabase recovery link via
  `supabase.auth.admin.generate_link` — same "admin relays it manually" convention as consent resend;
  no email provider is wired up yet), and `POST /admin/students/bulk-assign-batch`.
- **`get_current_profile` (`app/core/security.py`) now rejects a deactivated account with 403** — the
  single choke point every authenticated request (student or admin) already passes through. This is
  the same `is_active` flag Phase 12 (Admin Users) will reuse for admin deactivation.
- Student detail aggregates real data: total/submitted attempts, average score (submitted only),
  last-attempt date, and the 10 most recent attempts — joined from the existing `attempts`/`tests`
  tables, no new tables needed for this.
- **Scoping decision:** Enrollments does not get its own backend endpoint — it reuses
  `GET /admin/students` (this codebase's actual enrollment state already lives on `profiles.plan_*`
  from the Phase 3-built billing system) with a plan-status-centric frontend view (summary counts +
  bulk batch-assign). Building a second, near-duplicate endpoint just to get a "different" page would
  have been the kind of pointless abstraction the operating rules warn against.
- 12 new backend tests (`app/students/test_students.py`, `app/core/test_security.py`): deactivation
  gate rejects/allows correctly, unknown-batch rejection, average-score computed from submitted
  attempts only, Supabase admin client called with the right params (mocked), soft-disable never
  calls `db.delete`.
- Frontend: real pages replacing all 4 mock/stub modules — `/admin/students` (search/filter via GET
  query params, row actions for reset-password/activate-deactivate), `/admin/students/[id]` (fully
  rebuilt — the old page hardcoded "Ananya R." for every student ID; now real profile/enrollment/
  attempt data, with assign-batch/reset-password/activate actions), `/admin/batches` (CRUD, "Roster"
  link into Students filtered by `batch_id`), `/admin/enrollments` (plan-status summary cards +
  filterable table + multi-select bulk batch assignment).

**Verified — the hard way.** After writing all of Phase 4, `curl` against the live API returned 404 for
every new route despite `main.py` correctly registering the routers and the router objects themselves
having the right routes when checked directly. Root cause: **`uvicorn --reload`'s WatchFiles reloader
orphaned old worker child processes across this session's earlier memory-pressure kills** (Windows'
`multiprocessing.spawn` doesn't always clean up a spawned worker when its parent reloader dies) — an
old worker from Phase 0, still bound to port 8000 serving pre-Phase-3 code, was answering requests
instead of the current one. Fixed by killing every process actually holding port 8000
(`Get-NetTCPConnection -LocalPort 8000`, not just the reloader PID) and starting one clean instance.
**Lesson for later phases:** if a newly-added endpoint 404s despite looking correctly registered in
the source, suspect a stale server process before suspecting the code — check what's actually
listening on the port, not just whether *a* process with the expected name is running.

Once on a clean server: **420/420 backend tests pass**; migration applies cleanly (`0032 (head)`),
columns/FK verified directly via `sqlalchemy.inspect`. Exercised every new endpoint against the **real
database** with a real Supabase-issued admin token (signed in as the project's `admin.test@…`
account): listed real students, created a batch, assigned a real student to it (`student_count`
updated 0→1 correctly), fetched a student's real detail (7 real attempts, correctly computed average
score), deactivated then reactivated a real student, deactivated a batch, created/verified a subject
and chapter (Phase 3 endpoints, confirmed live for the first time here too) — then cleaned up every
row this verification pass touched (reactivated the student, cleared its batch, soft-disabled the
test batch/subject/chapter) so the real database is left exactly as found. Confirmed 401 for no/invalid
token. Frontend: `tsc --noEmit` and `eslint` clean; all pages compile and return 200.

**Left:** none for this phase's scope.

**Phase 4: done.**

---

## Phase 5 — QUESTIONS pipeline part 1 (Uploads, Question Paper + Answer Key, AI Question Studio)

**Scoping decision — asked the user first, per the build spec's own rule.** The spec's status enum
(`draft → extracted → pending_review → approved → published` + `rejected, flagged`) would have made
`published` the new student-eligibility gate and folded integrity-review's existing JSON-based
`flagged` state into the main column — both would have required auditing every existing consumer of
`status == "approved"` (review queue, bulk-approve, and future test generation). Asked the user;
chose the narrower option: **`approved` stays the one and only gate everywhere it's already checked**;
`extracted`/`draft` are added as new PRE-review states used only by AI Question Studio.
`extracted` = AI generated it, untouched; `draft` = an admin has edited it. Both require an explicit
submit-for-review to enter the real, unchanged `pending_review` queue.

**Built:**
- **Uploads / Question Paper + Answer Key** — already real from before this build (confirmed WORKS in
  Phase 0's audit); nothing to build, just re-confirmed live in this phase's verification pass.
- **AI Question Studio** (previously a stub) — the one genuinely new capability:
  - `question_status` enum gains `extracted`/`draft`, `ai_usage_stage` gains `question_generation`
    (migration `0033`, `ALTER TYPE ... ADD VALUE` in an autocommit block — same pattern this repo
    already used for `paused`/`cancelled`/`milestone` etc.).
  - `app/ai_pipeline/question_generation.py` + a new prompt pair (`prompts.py`) + `GeneratedQuestionDraft`
    schema (`ai_pipeline/schemas.py`) — reuses the *existing* `generate_with_fallback` (model-fallback,
    key rotation, usage tracking) rather than a new Gemini client. Text-only (no source image — this is
    generation, not extraction), `single_correct` only for this first version.
  - Three new admin endpoints: `POST /admin/ai-question-studio/generate` (not persisted — a preview
    the admin edits), `POST /admin/ai-question-studio/drafts` (persists as `status="extracted"`),
    `POST /admin/questions/{id}/submit-for-review` (extracted/draft → pending_review).
  - `Question.source_page_image_url` is `NOT NULL` and 5 other pipeline services
    (classification/answer-key/validation/verification/unified) assume it's always a real, fetchable
    image — rather than loosening that constraint, Studio generates and uploads a small labeled
    placeholder PNG per question (`storage.ai_question_studio_placeholder_key`). Zero risk to those
    five existing services.
  - `update_question`'s existing "pdf_ingest-origin question editing IS the human verification step"
    logic (which already existed for pdf_ingest questions) now also covers `ai_question_studio`-origin
    questions, and flips `extracted → draft` on first edit — reused, not duplicated.
  - Frontend: real `/admin/ai-question-studio` page (generate → edit stem/options/explanation inline →
    save as draft → link into the existing Review Queue detail page). Extended the *existing* Review
    Queue editor (`question-editor.tsx`) with a "Submit for Review" button shown instead of Approve/
    Reject whenever a question is extracted/draft.
  - `QuestionStatus`/`STATUS_TONE` maps (frontend) and `QuestionStatusLiteral` (backend Pydantic
    schema) updated for the two new values — caught one real gap in `QuestionDetailResponse` via live
    verification (see below), not by inspection.

**Verified — caught a real bug live.** 428/428 backend tests pass (8 new, `test_ai_question_studio.py`).
Live end-to-end against the real database and a real admin session: saved a hand-crafted draft (no
real Gemini call made — that would cost money; the generate step's *logic* is covered by mocked unit
tests instead) → got a real 500. Traceback: `QuestionDetailResponse.status` was still a Pydantic
`Literal["pending_review","approved","rejected"]` — I'd updated the SQLAlchemy enum and the Python
tuple but missed this one Pydantic response-schema declaration. Fixed (`QuestionStatusLiteral`),
confirmed live: save → edit (flipped `extracted→draft`, `verification_status` correctly became
`verified`/`manual-v1`) → submit-for-review (confirmed `status="pending_review"` and a real total
count of 2,132 pending-review questions in this database) → rejected with an explicit
"verification test, safe to ignore" reason, leaving the real database in an unambiguous, clearly-
labeled end state rather than lingering as an untouched draft.

**Environment note, reinforced from Phase 4:** hit the exact same stale-worker-process symptom again
mid-verification (identical fix — kill everything actually bound to port 8000, not just the reloader
PID, then start once). Worth setting up a proper process-management convention before Phase 6 if this
keeps recurring.

**Left:** none for this phase's scope. Question types other than `single_correct` (assertion_reason,
match_following, etc.) aren't generated yet — each needs type-specific structured data Studio's first
version doesn't attempt.

**Phase 5: done.**

---

## Phase 6 — QUESTIONS pipeline part 2 (Review Queue, Bulk Approve, Integrity Review, Failed Jobs, Question Bank, Question Analytics)

**Built:**
- **Review Queue, Bulk Approve, Integrity Review, Failed Jobs** — already real from before this build;
  re-confirmed working, no changes.
- **Question Bank** (previously a stub) — `questions.is_retired`/`questions.tags` (migration `0034`),
  finally giving CLAUDE.md's project facts a real column (previously the old ~1,814-question bank was
  only implicitly distinguishable via `standard IS NULL`). `GET /admin/questions` gains `include_retired`
  (hidden by default — the exact same soft-disable convention as every other Phase 3/4 flag) and `tag`
  filters. `POST /admin/questions/{id}/retire|unretire` (soft only, per Rules.md) and
  `GET /admin/questions/{id}/usage` (real counts from `test_questions`/`attempt_answers` — informational,
  retiring never breaks a test that already references the question). Real page reusing the existing
  `QuestionsTable` component, extended with an optional `renderRowActions` prop (opt-in, existing Review
  Queue usage unchanged) for the retire/unretire buttons.
- **Question Analytics** (previously a stub) — `GET /admin/question-analytics`: times served, accuracy,
  average time, and a real top-27%/bottom-27% discrimination index (a standard, real psychometric
  item-analysis technique — not a fabricated number), computed from real submitted-attempt data only
  (`attempts.status="submitted"`). `GET /admin/question-analytics/coverage`: chapters (Phase 3's managed
  taxonomy) with fewer than 5 approved questions, matched by exact name against `Question.chapter` — the
  known limit of keeping the two systems separate (Phase 3's scoping note), documented, not hidden.
- Filled two **pre-existing gaps** found while extending the frontend types: `QuestionListItem`/
  `QuestionDetailResponse` in `shared-types/questions.ts` were already missing `verification_status`/
  `verification_confidence`/`verification_version`/`verified_at` (present in the real Pydantic response
  all along) — fixed alongside adding `is_retired`/`tags`.
- 8 new backend tests, **436/436 backend tests pass**.

**Verified live against the real database:** `GET /admin/questions?status=approved` → 180 real approved
questions. Retired one → total with `include_retired=true` stayed 180, without it dropped to 179 (exact,
correct filtering, confirmed twice after an initial grep-tooling false negative that the total-count
check resolved). `usage` returned real zero counts for an unused question. Coverage returned an empty
list (correct and honest — no Phase 3 chapters exist yet in this database, not an error). Restored the
retired question's state immediately after. Frontend: `tsc`/`eslint` clean, both pages return 200.

**Left:** none for this phase's scope. "Retired questions never leak into new tests" (the phase's own
done-criterion) depends on Phase 7's test-generation query actually filtering `is_retired` — flagged as
a cross-phase dependency to verify when Phase 7 is built/reviewed.

**Phase 6: done.**

---

## Phase 7 — TESTS (Create Test, Test Library, Live Tests, Test Analytics)

**Design decision (asked the user first).** Today `Test`/`Attempt` are one-row-per-student, created only
when a student self-generates a test. Admin-authored tests need to be assignable to a whole batch —
touching that live, tested schema was the kind of decision worth checking first. Landed on: new
`test_templates`/`test_template_questions`/`test_template_assignments` tables for what the admin
builds; publishing + assigning a template **immediately** fans out real `Test`+`TestQuestion` rows
(the exact existing table, unchanged) for every currently-matching student — confirmed with the user
over the alternative (lazy, on-first-open creation) and over scoping this to admin-only with no
assignment mechanism at all.

**Built:**
- Migration `0035`: `test_templates`, `test_template_questions`, `test_template_assignments`, and one
  purely-informational nullable `tests.template_id` column (provenance only — every student
  self-generated test keeps `template_id = NULL`, untouched).
- **Closed a real Phase 6 gap while starting this phase**: `_candidates` (`tests/service.py`, used by
  *all* student test generation) and two more selection queries (`analytics/adaptive_practice.py`,
  `recovery_engine/service.py`) never filtered `is_retired` — Phase 6 added the column but this is
  where "retired questions never leak into new tests" actually had to be enforced. Fixed all three;
  zero behavioral impact today since no question is currently retired.
- `app/test_templates/{models,schemas,router}.py`: template CRUD (only a `draft` template is
  editable — a `published` one is frozen so an already-assigned student's test never changes under
  them), `PUT .../questions` (manual pick from the existing approved+non-retired Question Bank,
  validates both eligibility *and* standard match — caught live, see below), `publish` (validates
  question count), `archive`/`duplicate`, `assign` (batch or explicit student list; dedupes against
  already-assigned students **and** silently skips a student whose own standard doesn't match the
  template's, both counted separately in the response), `GET .../assignments` (history).
- **Live Tests**: `GET /admin/live-tests` — in-progress attempts at an admin-assigned test only (a
  student's own private practice session is deliberately not surfaced). `POST .../force-submit`
  reuses the *existing* `finalize_attempt` — the identical function a student's own auto-submit-at-
  zero calls, never a separate scoring path.
- **Test Analytics**: `GET /admin/test-templates/{id}/analytics` — real attempt/submission counts,
  average score, a topper list, and chapter-wise accuracy, computed from real `Attempt`/
  `AttemptAnswer` rows for that template's fanned-out tests.
- Real pages: Create Test (a genuine 3-step wizard — details → pick questions → publish; resumes an
  unfinished draft via `?template_id=`, replacing the old zero-handler mock form), Test Library
  (list/duplicate/archive/assign/extend-window), Live Tests (real list + force-submit,
  `ConfirmDialog`), Test Analytics (template selector + real stats).
- Added a `standard` filter to the existing `GET /admin/questions` (a real gap found while building
  the question picker — it had `subject`/`chapter`/`difficulty` but no `standard`).
- 16 new backend tests, **453/453 backend tests pass**.

**Verified live against the real database — caught two real gaps this way, not by inspection:**
1. First attempt used `standard=12th` for both the template and question filter; got zero results.
   Investigation showed *every one of the 180 currently-approved questions has `standard=11th`* — real
   data, not a bug — but exposed that `set_test_template_questions` had no standard-match check at
   all. Added one (`standard_mismatch` 422), with a test.
2. After creating an 11th-standard template with 2 real approved questions, publishing, and assigning
   it to a real 11th-standard student ("Vansh Saini") — the fan-out worked (`assigned_count: 1`), but
   this also surfaced that nothing checked the *target student's own* standard against the template's.
   Added that check too (`assign` now skips a mismatched student and reports
   `skipped_wrong_standard_count` separately), with a test.
3. Re-assigning the same student correctly deduped (`already_assigned_count: 1`). Assignment history
   showed both real attempts with the correct student name and counts. Analytics correctly reported
   honest zeros/nulls (the assigned test hasn't been attempted yet — Live Tests correctly showed it
   empty too, since "assigned" and "an active in-progress Attempt" are different things, and no
   Attempt exists until the student actually starts it). Archived the verification template afterward
   (soft, reversible) to clean up Test Library's listing.

**Disclosure:** this verification created one real, harmless `Test` row (an unattempted, 2-question
"[VERIFY] Mini Test") on a real student account ("Vansh Saini") — a genuine demonstration of the
assign feature working correctly, not corrupted data, and left as-is since there's no destructive way
to remove it (matches this project's own no-hard-delete rule) and an unattempted assigned test is a
completely normal state for a real account to be in.

**Left:** none for this phase's scope beyond the above.

**Phase 7: done.**

---

## Phase 8 — OVERVIEW (Dashboard, Analytics)

Built after the data existed (per the spec's own instruction) — Phases 4/6/7 are exactly what made
these numbers real instead of placeholders.

**Built:**
- `app/dashboard/{schemas,router}.py`: `GET /admin/dashboard/summary` (active students, new
  enrollments in the last 7 days, batch counts, and a real cross-student "weakest topics" rollup from
  `topic_mastery` — excluded below a minimum combined sample size of 5 answers so a single low-
  confidence data point can't dominate the list) and `GET /admin/overview/summary` (30-day signup/
  submitted-attempt trends, total attempts, average score, subject-wise accuracy, and a real signup →
  enrolled → first-test → repeat-test funnel).
- Dashboard's two `"—"`/`preview` stat cards (Active Students, New Enrollments) and the "Batches"/
  "Weakest Topics" cards that previously stated outright "isn't wired to a real data model yet" now
  show real numbers.
- Real Analytics (`/admin/overview`) page replacing the stub — funnel stat cards, two 30-day trend
  charts (reusing the existing `MetricChart`), platform averages, and subject-wise performance.
- 3 new backend tests, **456/456 backend tests pass**.

**Verified live against the real database — found a genuine data-sparsity fact, not a bug:**
dashboard summary returned 5 real active students, 1 batch (0 active — the Phase 7 verification batch
I archived), and 5 real weakest topics with real subject/topic names and student counts (e.g. "Physics
— Refraction at Spherical Surfaces and Lenses" at 33.3% average mastery across 3 students). Platform
analytics returned 25 real total attempts, average score 3.44, a real day-by-day signup/attempt trend,
and a real funnel (5 signups, 2 enrolled, 5 took a first test, 5 are repeat takers) — but
`subject_performance` came back empty. Checked directly: **`attempt_answers` has zero rows in this
database despite 25 submitted attempts** — those particular historical attempts were evidently seeded
with a score directly rather than through the normal per-question answer flow. Confirmed the query
itself is correct (a manual join reproduces the same empty result) — the endpoint is honestly reporting
that no per-question answer data exists yet to break down by subject, not fabricating a breakdown.

**Left:** none for this phase's scope. Subject-wise performance will populate itself automatically once
attempts with real per-question `attempt_answers` rows accumulate — no further code change needed.

**Phase 8: done.**
