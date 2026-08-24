"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { createClient } from "@/lib/supabase/client";
import { completeSignup } from "@/lib/api";
import { AuthSplitLayout } from "@/components/onboarding/AuthSplitLayout";

// Mirrors app/auth/service.py's is_minor() — client-side only to decide
// whether to show the parent-email field. The server recomputes and
// enforces this independently; this is a UX convenience, not the gate.
function isMinor(dob: string): boolean {
  if (!dob) return false;
  const birth = new Date(dob);
  if (Number.isNaN(birth.getTime())) return false;
  const today = new Date();
  let age = today.getFullYear() - birth.getFullYear();
  const beforeBirthday =
    today.getMonth() < birth.getMonth() ||
    (today.getMonth() === birth.getMonth() && today.getDate() < birth.getDate());
  if (beforeBirthday) age -= 1;
  return age < 18;
}

export default function SignupPage() {
  const router = useRouter();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [dateOfBirth, setDateOfBirth] = useState("");
  const [parentEmail, setParentEmail] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [pendingConfirmation, setPendingConfirmation] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const minor = isMinor(dateOfBirth);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);

    if (minor && !parentEmail.trim()) {
      setError("A parent or guardian email is required for accounts under 18.");
      return;
    }

    setSubmitting(true);

    const supabase = createClient();
    const { data, error: signUpError } = await supabase.auth.signUp({
      email,
      password,
      options: {
        // Stored in Supabase's user_metadata even before email confirmation —
        // the dashboard reads it back to provision the profile on first login
        // when confirmation happens out-of-band (see dashboard/page.tsx).
        data: { full_name: fullName, date_of_birth: dateOfBirth, parent_email: parentEmail || undefined },
        // Without this, Supabase falls back to the dashboard-configured Site
        // URL for the confirmation-email link. window.location.origin makes
        // it environment-aware — same pattern as the Google OAuth redirect
        // in login/page.tsx — so no hardcoded host and no new env var.
        emailRedirectTo: `${window.location.origin}/auth/callback`,
      },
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
        parent_email: parentEmail || undefined,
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

        {minor && (
          <Field label="Parent / guardian email">
            <input
              required
              type="email"
              value={parentEmail}
              onChange={(e) => setParentEmail(e.target.value)}
              className={inputClass}
            />
            <p className="mt-1.5 text-xs text-[#6b6f80]">
              Required for accounts under 18 — India&apos;s DPDP Act requires verified parental consent before you
              can use ConceptDNA.
            </p>
          </Field>
        )}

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
