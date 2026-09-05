import { redirect } from "next/navigation";
import { createClient } from "@/lib/supabase/server";
import { getMeOrNull, type ProfileResponse } from "@/lib/api";

// proxy.ts/middleware.ts only checks "is there a user," never role (Memory.md:
// role is always read from `profiles`, never a JWT claim) — every admin page
// needs this check, so it's extracted once rather than duplicated per page.
export async function requireAdmin(): Promise<{ profile: ProfileResponse; accessToken: string }> {
  const supabase = await createClient();
  const {
    data: { session },
  } = await supabase.auth.getSession();

  if (!session) {
    redirect("/login");
  }

  const profile = await getMeOrNull(session.access_token);

  // No profile yet isn't a role mismatch — it's the "first login after email
  // confirmation" case dashboard/page.tsx itself handles, so send it there
  // rather than to a confusing 403.
  if (!profile) {
    redirect("/dashboard");
  }

  // Admin accounts are provisioned server-side only (scripts/create_admin.py,
  // per Rules.md — "Admin is not self-serve"): a Student session reaching an
  // admin route is a genuine role mismatch, not a missing-profile edge case.
  if (profile.role !== "admin") {
    redirect("/403");
  }

  return { profile, accessToken: session.access_token };
}
