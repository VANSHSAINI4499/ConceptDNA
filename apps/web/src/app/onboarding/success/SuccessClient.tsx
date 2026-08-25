"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Card } from "@/components/Card";
import Button from "@/components/Button";
import { CheckIcon } from "@/components/Icons";
import { getBillingStatus } from "@/lib/api";
import type { BillingStatusResponse } from "@conceptdna/shared-types";

// Razorpay's own checkout "success" callback already got us here, but that
// is never trusted as proof of payment (see CheckoutClient.tsx) — this
// screen polls the real backend status, which only a verified webhook can
// flip to "active" (app/billing/router.py), and shows an honest waiting
// state instead of claiming success prematurely.
const POLL_INTERVAL_MS = 1500;
const POLL_TIMEOUT_MS = 20000;

export default function SuccessClient({ accessToken }: { accessToken: string }) {
  const [status, setStatus] = useState<BillingStatusResponse | null>(null);
  const [timedOut, setTimedOut] = useState(false);

  useEffect(() => {
    let cancelled = false;
    const start = Date.now();

    async function poll() {
      try {
        const result = await getBillingStatus(accessToken);
        if (cancelled) return;
        setStatus(result);
        if (result.plan_status === "active") return; // stop polling — done
      } catch {
        // transient network hiccup — keep polling until the timeout below
      }
      if (cancelled) return;
      if (Date.now() - start >= POLL_TIMEOUT_MS) {
        setTimedOut(true);
        return;
      }
      setTimeout(poll, POLL_INTERVAL_MS);
    }

    poll();
    return () => {
      cancelled = true;
    };
  }, [accessToken]);

  if (status?.plan_status === "active" && status.plan) {
    return (
      <main className="min-h-screen flex items-center justify-center px-4 py-16">
        <Card className="max-w-md w-full text-center" padding="lg">
          <div className="mx-auto h-16 w-16 rounded-full flex items-center justify-center text-white mb-6 bg-emerald-500">
            <CheckIcon size={28} />
          </div>
          <h1 className="font-serif text-2xl font-bold text-ink">Purchase successful</h1>
          <p className="mt-2 text-sm text-ink-60">
            You&apos;re enrolled in the {status.plan.name} plan.
          </p>

          <div className="mt-8 text-left rounded-lg border border-ink-60/15 p-5">
            <h3 className="text-xs font-semibold text-ink uppercase tracking-wide mb-3">Unlocked features</h3>
            <ul className="space-y-2.5">
              {status.plan.features.map((f) => (
                <li key={f} className="flex items-center gap-2.5 text-sm text-ink-60">
                  <CheckIcon size={14} className="text-helix shrink-0" />
                  <span>{f}</span>
                </li>
              ))}
            </ul>
          </div>

          <Link href="/student" className="block mt-8">
            <Button fullWidth size="lg">Go to Dashboard →</Button>
          </Link>
        </Card>
      </main>
    );
  }

  if (timedOut) {
    return (
      <main className="min-h-screen flex items-center justify-center px-4 py-16">
        <Card className="max-w-md w-full text-center" padding="lg">
          <h1 className="font-serif text-2xl font-bold text-ink">Still confirming your payment</h1>
          <p className="mt-2 text-sm text-ink-60">
            This is taking longer than usual. If the payment went through, your plan will activate automatically
            within a few minutes — check My Plan for the latest status.
          </p>
          <Link href="/student/my-plan" className="block mt-8">
            <Button fullWidth size="lg">Check My Plan →</Button>
          </Link>
        </Card>
      </main>
    );
  }

  return (
    <main className="min-h-screen flex items-center justify-center px-4 py-16">
      <Card className="max-w-md w-full text-center" padding="lg">
        <h1 className="font-serif text-xl font-bold text-ink">Confirming your payment…</h1>
        <p className="mt-2 text-sm text-ink-60">This usually takes just a few seconds.</p>
      </Card>
    </main>
  );
}
