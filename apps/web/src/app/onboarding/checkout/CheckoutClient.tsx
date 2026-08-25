"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Card } from "@/components/Card";
import Button from "@/components/Button";
import { ShieldCheckIcon } from "@/components/Icons";
import { ApiError, createOrder } from "@/lib/api";
import type { PlanResponse } from "@conceptdna/shared-types";

interface RazorpayInstance {
  open: () => void;
}

interface RazorpaySuccessResponse {
  razorpay_payment_id: string;
  razorpay_order_id: string;
  razorpay_signature: string;
}

interface RazorpayOptions {
  key: string;
  amount: number;
  currency: string;
  name: string;
  description?: string;
  order_id: string;
  handler: (response: RazorpaySuccessResponse) => void;
  modal?: { ondismiss?: () => void };
  theme?: { color?: string };
}

declare global {
  interface Window {
    Razorpay: new (options: RazorpayOptions) => RazorpayInstance;
  }
}

const RAZORPAY_SCRIPT_SRC = "https://checkout.razorpay.com/v1/checkout.js";

function loadRazorpayScript(): Promise<void> {
  return new Promise((resolve, reject) => {
    if (typeof window !== "undefined" && window.Razorpay) {
      resolve();
      return;
    }
    const existing = document.querySelector<HTMLScriptElement>(`script[src="${RAZORPAY_SCRIPT_SRC}"]`);
    if (existing) {
      existing.addEventListener("load", () => resolve());
      existing.addEventListener("error", () => reject(new Error("Failed to load the payment gateway.")));
      return;
    }
    const script = document.createElement("script");
    script.src = RAZORPAY_SCRIPT_SRC;
    script.onload = () => resolve();
    script.onerror = () => reject(new Error("Failed to load the payment gateway."));
    document.body.appendChild(script);
  });
}

export default function CheckoutClient({
  plan,
  accessToken,
}: {
  plan: PlanResponse;
  accessToken: string;
}) {
  const router = useRouter();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handlePay() {
    setLoading(true);
    setError(null);
    try {
      const order = await createOrder(accessToken, plan.code);
      await loadRazorpayScript();

      const razorpay = new window.Razorpay({
        key: order.key_id,
        amount: order.amount_inr * 100,
        currency: order.currency,
        name: "ConceptDNA",
        description: `${order.plan.name} plan`,
        order_id: order.gateway_order_id,
        handler: () => {
          // Razorpay's own checkout success callback is NOT treated as
          // proof of payment — only a verified server-side webhook
          // activates the plan (see app/billing/router.py, app/billing/
          // service.py). This just routes to a screen that polls the real
          // backend status until it reflects that.
          router.push(`/onboarding/success?payment_id=${order.payment_id}`);
        },
        theme: { color: "#17A398" },
      });
      razorpay.open();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Couldn't start checkout. Please try again.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="min-h-screen py-16 px-4">
      <div className="mx-auto max-w-3xl">
        <div className="text-center mb-10">
          <span className="text-xs font-semibold text-helix uppercase tracking-wide">Step 3 of 3</span>
          <h1 className="font-serif text-3xl font-bold text-ink mt-2">Secure Checkout</h1>
        </div>

        <Card className="p-6">
          <h3 className="font-serif text-sm font-semibold text-ink mb-4">Order Summary</h3>
          <div className="space-y-3 text-sm">
            <div className="flex justify-between text-ink-60">
              <span>{plan.name} Plan</span>
              <span className="font-mono text-ink">₹{plan.price_inr}</span>
            </div>
            <div className="flex justify-between text-ink-60">
              <span>Validity</span>
              <span className="font-mono text-ink">{plan.validity_days} days</span>
            </div>
            <div className="border-t border-ink-60/15 pt-3 flex justify-between font-semibold text-ink">
              <span>Total</span>
              <span className="font-mono">₹{plan.price_inr}</span>
            </div>
          </div>

          {error && <p className="mt-4 text-xs text-red-600">{error}</p>}

          <Button fullWidth size="lg" className="mt-6" onClick={handlePay} disabled={loading}>
            {loading ? "Starting checkout…" : `Pay ₹${plan.price_inr}`}
          </Button>
          <p className="mt-3 flex items-center justify-center gap-1.5 text-[11px] text-ink-60">
            <ShieldCheckIcon size={12} /> Handled securely by Razorpay — UPI, cards, netbanking &amp; wallets
          </p>
        </Card>
      </div>
    </main>
  );
}
