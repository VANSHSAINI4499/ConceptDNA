import { redirect } from "next/navigation";
import { createClient } from "@/lib/supabase/server";
import { getMeOrNull, type ProfileResponse } from "@/lib/api";

// Same reasoning as require-admin.ts: proxy.ts/middleware.ts only checks
// "is there a user," never role. A missing profile here just means
// dashboard/page.tsx's first-login completeSignup flow hasn't run yet —
// send back there rather than duplicating that logic.
export async function requireStudent(): Promise<{ profile: ProfileResponse; accessToken: string }> {
  const supabase = await createClient();
  const {
    data: { session },
  } = await supabase.auth.getSession();

  if (!session) {
    redirect("/login");
  }

  const profile = await getMeOrNull(session.access_token);

  if (!profile || profile.role !== "student") {
    redirect("/dashboard");
  }

  return { profile, accessToken: session.access_token };
}
