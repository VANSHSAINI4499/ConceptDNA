"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { ApiError, submitParentEmail } from "@/lib/api";
import { Input } from "@/components/Input";
import Button from "@/components/Button";

export default function ParentEmailForm({ accessToken }: { accessToken: string }) {
  const router = useRouter();
  const [parentEmail, setParentEmail] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitted, setSubmitted] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await submitParentEmail(accessToken, parentEmail);
      setSubmitted(true);
      router.refresh();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not save this. Please try again.");
    } finally {
      setSubmitting(false);
    }
  }

  if (submitted) {
    return (
      <p className="text-sm text-ink-60 leading-relaxed">
        Thanks — an admin will reach out to <span className="font-medium text-ink">{parentEmail}</span> to verify
        consent. Check back here once that&apos;s done.
      </p>
    );
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-3">
      <Input
        label="Parent / guardian email"
        type="email"
        required
        placeholder="parent@example.com"
        value={parentEmail}
        onChange={(e) => setParentEmail(e.target.value)}
      />
      <p className="text-xs text-ink-60">
        We&apos;ll use this to send your parent/guardian a verification link.
      </p>
      {error && <p className="text-sm text-signal">{error}</p>}
      <Button type="submit" fullWidth loading={submitting} disabled={submitting}>
        Submit
      </Button>
    </form>
  );
}
