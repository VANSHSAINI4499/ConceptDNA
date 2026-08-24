import { NextResponse } from "next/server";
import { createClient } from "@/lib/supabase/server";

// Supabase's standard OAuth callback for the @supabase/ssr PKCE flow —
// Google redirects back to Supabase, which then redirects here with a
// `code` param. This exchanges that code for a session using the existing
// cookie-backed server client (lib/supabase/server.ts) — it never talks to
// Google directly, Supabase Auth remains the only OAuth client. Every auth
// method (email/password or Google) converges on /dashboard afterward,
// which already handles profile creation and the phone-verification gate
// identically regardless of how the session was created.
export async function GET(request: Request) {
  const { searchParams, origin } = new URL(request.url);
  const code = searchParams.get("code");

  if (code) {
    const supabase = await createClient();
    const { error } = await supabase.auth.exchangeCodeForSession(code);
    if (!error) {
      return NextResponse.redirect(`${origin}/dashboard`);
    }
  }

  return NextResponse.redirect(`${origin}/login?error=oauth_failed`);
}
