import { redirect } from "next/navigation";
import { headers } from "next/headers";
import { requireStudent } from "@/lib/require-student";
import Sidebar from "@/components/student/Sidebar";

export default async function StudentLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const { profile } = await requireStudent();

  // Phone verification (MSG91 OTP) is the required hard gate for every
  // student route — independent of, and not a replacement for, the
  // parental-consent gate below.
  if (!profile.phone_verified) {
    redirect("/verify-phone");
  }

  // Rules.md: verifiable parental consent is required before collecting
  // anything beyond the signup form from a declared under-18 user. Blocks
  // every /student/* route until consent_status is "verified" — see
  // /consent-pending (outside this layout, so it isn't gated by itself).
  if (profile.is_minor && profile.consent_status !== "verified") {
    redirect("/consent-pending");
  }

  // Phase 3: the backend authorization gate (require_active_plan) already
  // blocks every paid API call for a non-active student — this is the
  // frontend mirror of that, not a substitute for it. plan_status is
  // already lazily synced (expired flip) by the backend before this read
  // (see app/core/security.py's get_current_profile), so this check is
  // never stale by more than one request. /access-restricted (outside this
  // layout, so it isn't gated by itself) shows the required expiry message
  // when reason=expired, and links to /onboarding/plans either way.
  //
  // /student/my-plan is exempt: it's the one page a non-active student
  // legitimately needs to reach (to see billing history, a pending
  // payment's status, or the Renew/View Plans CTA) — its own page.tsx
  // already renders a correct "no active plan"/"expired" branch for
  // exactly this case (see that file). A blanket redirect made that
  // branch permanently unreachable through normal navigation, not just a
  // rare race window. Middleware forwards the current pathname via the
  // x-pathname header (see lib/supabase/middleware.ts) since a Server
  // Component layout has no other way to read it.
  const pathname = (await headers()).get("x-pathname") ?? "";
  const isMyPlanPage = pathname === "/student/my-plan";
  if (profile.plan_status !== "active" && !isMyPlanPage) {
    redirect(`/access-restricted${profile.plan_status === "expired" ? "?reason=expired" : ""}`);
  }

  return (
    <div className="flex min-h-screen bg-paper text-ink antialiased">
      {/* Fixed Desktop Sidebar */}
      <Sidebar
        studentName={profile.full_name || "Student"}
        studentEmail={profile.email}
        isMinor={profile.is_minor}
        consentStatus={profile.consent_status}
      />

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0 overflow-y-auto">
        {children}
      </div>
    </div>
  );
}
