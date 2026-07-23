"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { createClient } from "@/lib/supabase/client";
import { completeSignup } from "@/lib/api";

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
      <main className="flex flex-1 items-center justify-center px-4">
        <div className="max-w-sm text-center">
          <h1 className="font-serif text-xl">Confirm your email</h1>
          <p className="mt-3 text-sm text-ink-60">
            We sent a confirmation link to {email}. Follow it, then come back and log in.
          </p>
        </div>
      </main>
    );
  }

  return (
    <main className="flex flex-1 items-center justify-center px-4 py-12">
      <div className="w-full max-w-sm">
        <h1 className="font-serif text-xl">Create your account</h1>
        <p className="mt-1 text-sm text-ink-60">Student signup.</p>

        <form onSubmit={handleSubmit} className="mt-8 space-y-4">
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

          {error && <p className="text-sm text-signal">{error}</p>}

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded bg-helix py-2 text-sm font-medium text-paper disabled:opacity-60"
          >
            {submitting ? "Creating account…" : "Create account"}
          </button>
        </form>

        <p className="mt-6 text-sm text-ink-60">
          Already have an account?{" "}
          <a href="/login" className="text-helix underline">
            Log in
          </a>
        </p>
      </div>
    </main>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="block">
      <span className="text-sm text-ink-60">{label}</span>
      <div className="mt-1">{children}</div>
    </label>
  );
}

const inputClass =
  "w-full rounded border border-ink-60/30 bg-paper px-3 py-2 text-sm text-ink outline-none focus:border-helix";
