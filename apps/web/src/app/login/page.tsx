"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { createClient } from "@/lib/supabase/client";
import { AuthSplitLayout } from "@/components/onboarding/AuthSplitLayout";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [googleSubmitting, setGoogleSubmitting] = useState(false);

  async function handleGoogleLogin() {
    setError(null);
    setGoogleSubmitting(true);

    const supabase = createClient();
    // signInWithOAuth redirects the whole page to Google — it never
    // returns normally on success. redirectTo uses the current origin so
    // this works unchanged in dev and production without a hardcoded URL
    // or a new env var; /auth/callback finishes the Supabase code exchange
    // and hands off to the exact same /dashboard routing every other login
    // method already uses.
    const { error: oauthError } = await supabase.auth.signInWithOAuth({
      provider: "google",
      options: { redirectTo: `${window.location.origin}/auth/callback` },
    });

    if (oauthError) {
      setError(oauthError.message);
      setGoogleSubmitting(false);
    }
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);

    const supabase = createClient();
    const { error: signInError } = await supabase.auth.signInWithPassword({
      email,
      password,
    });

    if (signInError) {
      setError(signInError.message);
      setSubmitting(false);
      return;
    }

    router.push("/dashboard");
    router.refresh();
  }

  return (
    <AuthSplitLayout
      eyebrow="Welcome back"
      title="Log in"
      description="Student and Admin use the same login."
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <label className="block">
          <span className="text-sm text-[#6b6f80]">Email</span>
          <input
            required
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className={authInputClass}
          />
        </label>

        <label className="block">
          <div className="flex items-center justify-between">
            <span className="text-sm text-[#6b6f80]">Password</span>
            <a href="/forgot-password" className="text-xs text-[#3b82f6] font-medium">
              Forgot password?
            </a>
          </div>
          <input
            required
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className={authInputClass}
          />
        </label>

        {error && <p className="text-sm text-red-600">{error}</p>}

        <button
          type="submit"
          disabled={submitting}
          className="w-full rounded-md py-2.5 text-sm font-medium text-white bg-[#3b82f6] hover:bg-[#2563eb] disabled:opacity-60 transition-colors"
        >
          {submitting ? "Logging in…" : "Log in"}
        </button>
      </form>

      <div className="mt-6 flex items-center gap-3">
        <div className="h-px flex-1 bg-[#14182b]/10" />
        <span className="text-xs text-[#6b6f80]">or</span>
        <div className="h-px flex-1 bg-[#14182b]/10" />
      </div>

      <button
        type="button"
        onClick={handleGoogleLogin}
        disabled={googleSubmitting}
        className="mt-6 w-full flex items-center justify-center gap-3 rounded-md border border-[#14182b]/15 bg-white py-2.5 text-sm font-medium text-[#14182b] hover:bg-[#14182b]/5 disabled:opacity-60 transition-colors"
      >
        <GoogleGlyph />
        {googleSubmitting ? "Redirecting…" : "Continue with Google"}
      </button>

      <p className="mt-6 text-sm text-[#6b6f80]">
        Need an account?{" "}
        <a href="/signup" className="text-[#3b82f6] font-medium">
          Sign up
        </a>
      </p>
    </AuthSplitLayout>
  );
}

const authInputClass =
  "mt-1 w-full rounded-md border border-[#14182b]/15 bg-white px-3 py-2.5 text-sm text-[#14182b] outline-none focus:border-[#3b82f6] focus:ring-2 focus:ring-[#3b82f6]/20 transition-shadow";

// Google's official multi-color "G" mark — kept local to this button since
// it's a brand glyph, not part of the app's monochrome icon set
// (components/Icons.tsx).
function GoogleGlyph() {
  return (
    <svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true">
      <path
        fill="#4285F4"
        d="M17.64 9.2c0-.64-.06-1.25-.16-1.84H9v3.48h4.84a4.14 4.14 0 0 1-1.8 2.72v2.26h2.92c1.7-1.57 2.68-3.88 2.68-6.62z"
      />
      <path
        fill="#34A853"
        d="M9 18c2.43 0 4.47-.8 5.96-2.18l-2.92-2.26c-.81.54-1.85.86-3.04.86-2.34 0-4.32-1.58-5.03-3.7H.96v2.33A9 9 0 0 0 9 18z"
      />
      <path
        fill="#FBBC05"
        d="M3.97 10.72A5.4 5.4 0 0 1 3.68 9c0-.6.1-1.18.29-1.72V4.95H.96A9 9 0 0 0 0 9c0 1.45.35 2.83.96 4.05z"
      />
      <path
        fill="#EA4335"
        d="M9 3.58c1.32 0 2.51.46 3.44 1.35l2.59-2.59A8.94 8.94 0 0 0 9 0 9 9 0 0 0 .96 4.95l3.01 2.33C4.68 5.16 6.66 3.58 9 3.58z"
      />
    </svg>
  );
}
