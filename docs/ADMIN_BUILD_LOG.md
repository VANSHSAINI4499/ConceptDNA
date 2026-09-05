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
