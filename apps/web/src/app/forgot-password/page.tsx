"use client";

import { useState } from "react";
import { createClient } from "@/lib/supabase/client";
import { AuthSplitLayout } from "@/components/onboarding/AuthSplitLayout";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [sent, setSent] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);

    const supabase = createClient();
    // Supabase returns success here regardless of whether the email is
    // registered — don't ask it, and don't show a different message for
    // "not found" vs "sent", or this becomes an account-enumeration probe.
    await supabase.auth.resetPasswordForEmail(email, {
      redirectTo: `${window.location.origin}/reset-password`,
    });
    setSent(true);
    setSubmitting(false);
  }

  if (sent) {
    return (
      <AuthSplitLayout
        eyebrow="Almost there"
        title="Check your email"
        description={`If ${email} has a ConceptDNA account, we sent a password reset link to it. Follow it to set a new password.`}
      >
        <a href="/login" className="inline-block text-sm text-[#3b82f6] font-medium">
          Back to log in →
        </a>
      </AuthSplitLayout>
    );
  }

  return (
    <AuthSplitLayout
      eyebrow="Reset password"
      title="Forgot your password?"
      description="Enter your account email and we'll send you a reset link."
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <label className="block">
          <span className="text-sm text-[#6b6f80]">Email</span>
          <input
            required
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="mt-1 w-full rounded-md border border-[#14182b]/15 bg-white px-3 py-2.5 text-sm text-[#14182b] outline-none focus:border-[#3b82f6] focus:ring-2 focus:ring-[#3b82f6]/20 transition-shadow"
          />
        </label>

        <button
          type="submit"
          disabled={submitting}
          className="w-full rounded-md py-2.5 text-sm font-medium text-white bg-[#3b82f6] hover:bg-[#2563eb] disabled:opacity-60 transition-colors"
        >
          {submitting ? "Sending…" : "Send reset link"}
        </button>
      </form>

      <p className="mt-6 text-sm text-[#6b6f80]">
        Remembered it?{" "}
        <a href="/login" className="text-[#3b82f6] font-medium">
          Log in
        </a>
      </p>
    </AuthSplitLayout>
  );
}
