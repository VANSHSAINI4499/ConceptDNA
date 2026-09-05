import type { ProfileResponse } from "@/lib/api";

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
 * Single seam for admin nav/route visibility. MVP ships exactly one admin
 * role (Rules.md / PRD.md — no mentor or super-admin tier), so every module
 * is visible to any admin today. Phase 12 (Roles & Permissions) swaps the
 * body of this function for a real role_permissions lookup without any
 * caller needing to change. `module` is unused today for that reason.
 */
export function canAccess(role: ProfileResponse["role"] | undefined | null, module: AdminModule): boolean {
  void module;
  return role === "admin";
}
