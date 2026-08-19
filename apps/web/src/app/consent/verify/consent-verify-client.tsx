"use client";

import { useState } from "react";
import { ApiError, verifyConsent } from "@/lib/api";
import Button from "@/components/Button";
import { CheckIcon } from "@/components/Icons";

export default function ConsentVerifyClient({
  token,
  studentName,
  studentEmail,
}: {
  token: string;
  studentName: string;
  studentEmail: string;
}) {
  const [state, setState] = useState<"idle" | "loading" | "done" | "error">("idle");
  const [error, setError] = useState<string | null>(null);

  async function handleConfirm() {
    setState("loading");
    setError(null);
    try {
      await verifyConsent(token);
      setState("done");
    } catch (err) {
      setState("error");
      setError(err instanceof ApiError ? err.message : "Could not record your consent. Please try again.");
    }
  }

  if (state === "done") {
    return (
      <div className="mt-2 text-center">
        <div className="flex h-11 w-11 items-center justify-center rounded-full bg-helix/10 text-helix mb-3 mx-auto">
          <CheckIcon size={22} />
        </div>
        <p className="text-sm text-ink">
          Thank you — consent recorded for <span className="font-medium">{studentName}</span>. They now have full
          access to ConceptDNA.
        </p>
      </div>
    );
  }

  return (
    <div>
      <div className="rounded-lg border border-ink-60/15 bg-paper-card p-4 text-sm">
        <p className="text-ink-60">You are confirming consent for:</p>
        <p className="mt-1 font-medium text-ink">{studentName}</p>
        <p className="text-ink-60 text-xs">{studentEmail}</p>
      </div>

      <p className="mt-4 text-xs text-ink-60 leading-relaxed">
        By clicking below, you confirm that you are the parent or legal guardian of this student and consent to
        ConceptDNA collecting and processing their test performance data to provide the service.
      </p>

      {error && <p className="mt-3 text-sm text-signal">{error}</p>}

      <Button className="mt-5 w-full" size="md" onClick={handleConfirm} loading={state === "loading"}>
        I confirm — I am the parent/guardian
      </Button>
    </div>
  );
}
