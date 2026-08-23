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
      date_of_birth?: string;
      parent_email?: string;
    };
    profile = await completeSignup(session.access_token, {
      full_name: metadata.full_name ?? "",
      date_of_birth: metadata.date_of_birth ?? "",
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
