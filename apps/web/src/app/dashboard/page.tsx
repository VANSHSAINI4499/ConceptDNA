import { redirect } from "next/navigation";
import { createClient } from "@/lib/supabase/server";
import { completeSignup, getMeOrNull } from "@/lib/api";

// Not a visible screen — a routing waypoint. login/signup land here, and
// require-admin.ts/require-student.ts bounce a wrong-role session back here
// too, so this is also where a first-login profile gets completed (see
// Memory.md Phase 1: email confirmation happens out-of-band, so the profile
// row doesn't exist until the first post-confirmation login hits this path).
// Once the role is known, redirect straight to the real portal instead of
// showing an intermediate "click here" page.
export default async function DashboardPage() {
  const supabase = await createClient();
  const {
    data: { session },
  } = await supabase.auth.getSession();

  if (!session) {
    redirect("/login");
  }

  let profile = await getMeOrNull(session.access_token);

  if (!profile) {
    const {
      data: { user },
    } = await supabase.auth.getUser();
    const metadata = (user?.user_metadata ?? {}) as {
      full_name?: string;
      name?: string;
      date_of_birth?: string;
      parent_email?: string;
    };

    // Google (and any future OAuth provider) never supplies a date of
    // birth — the parental-consent gate genuinely needs it, so route to a
    // short one-field completion step instead of calling completeSignup
    // with an empty date, which the backend correctly rejects. The
    // existing email/password signup always sets date_of_birth in
    // user_metadata at signup time (see signup/page.tsx), so that path
    // never reaches this branch.
    if (!metadata.date_of_birth) {
      redirect("/onboarding/complete-profile");
    }

    profile = await completeSignup(session.access_token, {
      full_name: metadata.full_name ?? metadata.name ?? "",
      date_of_birth: metadata.date_of_birth,
      parent_email: metadata.parent_email,
    });
  }

  // Phone verification is the required gate for students (Rules.md-level
  // decision, not parental consent) — a brand-new student is routed
  // straight into it before ever reaching /student.
  if (profile.role === "student" && !profile.phone_verified) {
    redirect("/verify-phone");
  }

  redirect(profile.role === "admin" ? "/admin" : "/student");
}
