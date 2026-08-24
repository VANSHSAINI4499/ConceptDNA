"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { createClient } from "@/lib/supabase/client";
import { completeSignup } from "@/lib/api";
import { AuthSplitLayout } from "@/components/onboarding/AuthSplitLayout";

// Reached only when a session exists but user_metadata has no
// date_of_birth — today that means a Google (or any future OAuth
// provider) sign-in, since Google never supplies a birth date and the
// parental-consent gate (PRD.md / DPDP Act) needs to know it. Collects the
// one field the provider can't give us, then completes signup through the
// exact same backend endpoint the email/password flow already uses — see
// dashboard/page.tsx for the redirect that sends users here.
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

export default function CompleteProfilePage() {
  const router = useRouter();
  const [fullName, setFullName] = useState("");
  const [dateOfBirth, setDateOfBirth] = useState("");
  const [parentEmail, setParentEmail] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [ready, setReady] = useState(false);

  const minor = isMinor(dateOfBirth);

  useEffect(() => {
    const supabase = createClient();
    supabase.auth.getUser().then(({ data: { user } }) => {
      if (!user) {
        router.push("/login");
        return;
      }
      const metadata = (user.user_metadata ?? {}) as { full_name?: string; name?: string };
      setFullName(metadata.full_name ?? metadata.name ?? "");
      setReady(true);
    });
  }, [router]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);

    if (minor && !parentEmail.trim()) {
      setError("A parent or guardian email is required for accounts under 18.");
      return;
    }

    setSubmitting(true);

    const supabase = createClient();
    const {
      data: { session },
    } = await supabase.auth.getSession();

    if (!session) {
      router.push("/login");
      return;
    }

    try {
      await completeSignup(session.access_token, {
        full_name: fullName,
        date_of_birth: dateOfBirth,
        parent_email: parentEmail || undefined,
      });
      router.push("/dashboard");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not complete your profile.");
      setSubmitting(false);
    }
  }

  return (
    <AuthSplitLayout
      eyebrow="One more step"
      title="Complete your profile"
      description="We need a couple more details before you can continue."
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <label className="block">
          <span className="text-sm text-[#6b6f80]">Full name</span>
          <input
            required
            type="text"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            className={inputClass}
          />
        </label>

        <label className="block">
          <span className="text-sm text-[#6b6f80]">Date of birth</span>
          <input
            required
            type="date"
            value={dateOfBirth}
            onChange={(e) => setDateOfBirth(e.target.value)}
            className={inputClass}
          />
        </label>

        {minor && (
          <label className="block">
            <span className="text-sm text-[#6b6f80]">Parent / guardian email</span>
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
          </label>
        )}

        {error && <p className="text-sm text-red-600">{error}</p>}

        <button
          type="submit"
          disabled={submitting || !ready}
          className="w-full rounded-md py-2.5 text-sm font-medium text-white bg-[#3b82f6] hover:bg-[#2563eb] disabled:opacity-60 transition-colors"
        >
          {submitting ? "Saving…" : "Continue"}
        </button>
      </form>
    </AuthSplitLayout>
  );
}

const inputClass =
  "mt-1 w-full rounded-md border border-[#14182b]/15 bg-white px-3 py-2.5 text-sm text-[#14182b] outline-none focus:border-[#3b82f6] focus:ring-2 focus:ring-[#3b82f6]/20 transition-shadow";
