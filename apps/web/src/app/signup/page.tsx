"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { createClient } from "@/lib/supabase/client";
import { completeSignup } from "@/lib/api";
import { AuthSplitLayout } from "@/components/onboarding/AuthSplitLayout";

export default function SignupPage() {
  const router = useRouter();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [dateOfBirth, setDateOfBirth] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [pendingConfirmation, setPendingConfirmation] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);

    const supabase = createClient();
    const { data, error: signUpError } = await supabase.auth.signUp({
      email,
      password,
      // Stored in Supabase's user_metadata even before email confirmation —
      // the dashboard reads it back to provision the profile on first login
      // when confirmation happens out-of-band (see dashboard/page.tsx).
      options: { data: { full_name: fullName, date_of_birth: dateOfBirth } },
    });

    if (signUpError) {
      setError(signUpError.message);
      setSubmitting(false);
      return;
    }

    if (!data.session) {
      // This project has email confirmation enabled — there is no session
      // yet to create the profile with, so we stop here. The dashboard
      // finishes profile creation from user_metadata on first login instead.
      setPendingConfirmation(true);
      setSubmitting(false);
      return;
    }

    try {
      await completeSignup(data.session.access_token, {
        full_name: fullName,
        date_of_birth: dateOfBirth,
      });
      router.push("/dashboard");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Signup could not be completed.");
      setSubmitting(false);
    }
  }

  if (pendingConfirmation) {
    return (
      <AuthSplitLayout
        eyebrow="Almost there"
        title="Confirm your email"
        description={`We sent a confirmation link to ${email}. Follow it, then come back and log in.`}
      >
        <a href="/login" className="inline-block text-sm text-[#3b82f6] font-medium">
          Back to log in →
        </a>
      </AuthSplitLayout>
    );
  }

  return (
    <AuthSplitLayout eyebrow="Get started" title="Create your account" description="Student signup.">
      <form onSubmit={handleSubmit} className="space-y-4">
        <Field label="Full name">
          <input
            required
            type="text"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            className={inputClass}
          />
        </Field>

        <Field label="Date of birth">
          <input
            required
            type="date"
            value={dateOfBirth}
            onChange={(e) => setDateOfBirth(e.target.value)}
            className={inputClass}
          />
        </Field>

        <Field label="Email">
          <input
            required
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className={inputClass}
          />
        </Field>

        <Field label="Password">
          <input
            required
            minLength={8}
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className={inputClass}
          />
        </Field>

        {error && <p className="text-sm text-red-600">{error}</p>}

        <button
          type="submit"
          disabled={submitting}
          className="w-full rounded-md py-2.5 text-sm font-medium text-white bg-[#3b82f6] hover:bg-[#2563eb] disabled:opacity-60 transition-colors"
        >
          {submitting ? "Creating account…" : "Create account"}
        </button>
      </form>

      <p className="mt-6 text-sm text-[#6b6f80]">
        Already have an account?{" "}
        <a href="/login" className="text-[#3b82f6] font-medium">
          Log in
        </a>
      </p>
    </AuthSplitLayout>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="block">
      <span className="text-sm text-[#6b6f80]">{label}</span>
      <div className="mt-1">{children}</div>
    </label>
  );
}

const inputClass =
  "w-full rounded-md border border-[#14182b]/15 bg-white px-3 py-2.5 text-sm text-[#14182b] outline-none focus:border-[#3b82f6] focus:ring-2 focus:ring-[#3b82f6]/20 transition-shadow";
