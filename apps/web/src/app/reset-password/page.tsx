"use client";

import { useEffect, useState } from "react";
import { createClient } from "@/lib/supabase/client";
import { AuthSplitLayout } from "@/components/onboarding/AuthSplitLayout";

export default function ResetPasswordPage() {
  const [ready, setReady] = useState(false);
  const [validLink, setValidLink] = useState(false);
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [done, setDone] = useState(false);

  useEffect(() => {
    // The reset-password link puts a recovery token in the URL — the
    // Supabase client picks it up and fires this event once it's turned
    // that into a real (temporary) session. Without a valid link, no
    // session ever appears and the form below stays hidden.
    const supabase = createClient();
    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((event) => {
      if (event === "PASSWORD_RECOVERY") {
        setValidLink(true);
        setReady(true);
      }
    });

    supabase.auth.getSession().then(({ data: { session } }) => {
      if (session) {
        setValidLink(true);
      }
      setReady(true);
    });

    return () => subscription.unsubscribe();
  }, []);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);

    if (password.length < 8) {
      setError("Password must be at least 8 characters.");
      return;
    }
    if (password !== confirmPassword) {
      setError("Passwords don't match.");
      return;
    }

    setSubmitting(true);
    const supabase = createClient();
    const { error: updateError } = await supabase.auth.updateUser({ password });

    if (updateError) {
      setError(updateError.message);
      setSubmitting(false);
      return;
    }

    setDone(true);
    setSubmitting(false);
  }

  if (done) {
    return (
      <AuthSplitLayout
        eyebrow="Done"
        title="Password updated"
        description="Your password has been changed. Log in with your new password."
      >
        <a href="/login" className="inline-block text-sm text-[#3b82f6] font-medium">
          Back to log in →
        </a>
      </AuthSplitLayout>
    );
  }

  if (ready && !validLink) {
    return (
      <AuthSplitLayout
        eyebrow="Reset password"
        title="This link isn't valid"
        description="This password reset link is invalid or has expired. Request a new one."
      >
        <a href="/forgot-password" className="inline-block text-sm text-[#3b82f6] font-medium">
          Request a new link →
        </a>
      </AuthSplitLayout>
    );
  }

  return (
    <AuthSplitLayout eyebrow="Reset password" title="Set a new password" description="Choose a new password for your account.">
      {!ready ? (
        <p className="text-sm text-[#6b6f80]">Checking your link…</p>
      ) : (
        <form onSubmit={handleSubmit} className="space-y-4">
          <label className="block">
            <span className="text-sm text-[#6b6f80]">New password</span>
            <input
              required
              minLength={8}
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="mt-1 w-full rounded-md border border-[#14182b]/15 bg-white px-3 py-2.5 text-sm text-[#14182b] outline-none focus:border-[#3b82f6] focus:ring-2 focus:ring-[#3b82f6]/20 transition-shadow"
            />
          </label>

          <label className="block">
            <span className="text-sm text-[#6b6f80]">Confirm new password</span>
            <input
              required
              minLength={8}
              type="password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              className="mt-1 w-full rounded-md border border-[#14182b]/15 bg-white px-3 py-2.5 text-sm text-[#14182b] outline-none focus:border-[#3b82f6] focus:ring-2 focus:ring-[#3b82f6]/20 transition-shadow"
            />
          </label>

          {error && <p className="text-sm text-red-600">{error}</p>}

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-md py-2.5 text-sm font-medium text-white bg-[#3b82f6] hover:bg-[#2563eb] disabled:opacity-60 transition-colors"
          >
            {submitting ? "Updating…" : "Update password"}
          </button>
        </form>
      )}
    </AuthSplitLayout>
  );
}
