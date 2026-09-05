// One key per sidebar module (ADMIN_PANEL_BUILD.md §1's 36 modules).
export type AdminModule =
  | "dashboard"
  | "analytics"
  | "students"
  | "consent-review"
  | "batches"
  | "enrollments"
  | "study-material"
  | "subjects"
  | "chapters"
  | "test-library"
  | "create-test"
  | "live-tests"
  | "test-analytics"
  | "question-bank"
  | "question-papers"
  | "ai-question-studio"
  | "review-queue"
  | "question-analytics"
  | "uploads"
  | "bulk-approve"
  | "integrity-review"
  | "failed-jobs"
  | "ai-analysis"
  | "adaptive-engine"
  | "recommendations"
  | "notifications"
  | "announcements"
  | "support-tickets"
  | "subscriptions"
  | "payments"
  | "coupons"
  | "admin-users"
  | "roles-permissions"
  | "audit-logs"
  | "system-health"
  | "settings";

/**
 * Single seam for admin nav/route visibility. Phase 12 (Roles & Permissions,
 * ADMIN_PANEL_BUILD.md) replaced the old hardcoded `role === "admin"` body
 * with a real lookup: `permittedModules` is the current admin's own role's
 * granted sidebar modules, fetched once server-side
 * (GET /roles-permissions/my-permissions, app/roles_permissions/) and
 * passed down from apps/web/src/app/admin/layout.tsx. Sidebar-visibility
 * scope only — the backend's require_admin dependency is unaffected by the
 * matrix an admin edits on /admin/roles-permissions (see the Phase 12
 * build log for that scope decision), so a revoked module here never locks
 * anyone out of the underlying API.
 */
export function canAccess(permittedModules: readonly string[], module: AdminModule): boolean {
  return permittedModules.includes(module);
}
