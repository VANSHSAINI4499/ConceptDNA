"use client";

import Link from "next/link";
import { useState } from "react";
import { Card } from "@/components/Card";
import Button from "@/components/Button";
import { ShieldCheckIcon } from "@/components/Icons";

const METHODS = [
  { id: "upi", label: "UPI" },
  { id: "card", label: "Card" },
  { id: "netbanking", label: "Net Banking" },
  { id: "wallet", label: "Wallet" },
] as const;

export default function CheckoutPage() {
  const [method, setMethod] = useState<(typeof METHODS)[number]["id"]>("upi");

  return (
    <main className="min-h-screen py-16 px-4">
      <div className="mx-auto max-w-4xl">
        <div className="text-center mb-10">
          <span className="text-xs font-semibold text-helix uppercase tracking-wide">Step 3 of 3</span>
          <h1 className="font-serif text-3xl font-bold text-ink mt-2">Secure Checkout</h1>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-[1.4fr_1fr] gap-6">
          <Card className="bg-form-surface">
            <div className="flex gap-2 mb-6 border-b border-[#14182b]/10 pb-4">
              {METHODS.map((m) => (
                <button
                  key={m.id}
                  onClick={() => setMethod(m.id)}
                  className={`px-3.5 py-2 rounded-md text-xs font-medium transition-colors ${
                    method === m.id
                      ? "text-white bg-[#3b82f6]"
                      : "text-[#6b6f80] hover:text-[#14182b] border border-[#14182b]/10"
                  }`}
                >
                  {m.label}
                </button>
              ))}
            </div>

            {method === "upi" && (
              <div className="space-y-4">
                <label className="block">
                  <span className="text-sm text-[#6b6f80]">UPI ID</span>
                  <input
                    placeholder="yourname@upi"
                    className="mt-1 w-full rounded-md border border-[#14182b]/15 bg-white px-3 py-2.5 text-sm text-[#14182b] outline-none focus:border-[#3b82f6]"
                  />
                </label>
              </div>
            )}

            {method === "card" && (
              <div className="space-y-4">
                <label className="block">
                  <span className="text-sm text-[#6b6f80]">Card Number</span>
                  <input
                    placeholder="1234 5678 9012 3456"
                    className="mt-1 w-full rounded-md border border-[#14182b]/15 bg-white px-3 py-2.5 text-sm text-[#14182b] outline-none focus:border-[#3b82f6]"
                  />
                </label>
                <div className="grid grid-cols-2 gap-4">
                  <label className="block">
                    <span className="text-sm text-[#6b6f80]">Expiry</span>
                    <input
                      placeholder="MM/YY"
                      className="mt-1 w-full rounded-md border border-[#14182b]/15 bg-white px-3 py-2.5 text-sm text-[#14182b] outline-none focus:border-[#3b82f6]"
                    />
                  </label>
                  <label className="block">
                    <span className="text-sm text-[#6b6f80]">CVV</span>
                    <input
                      placeholder="123"
                      className="mt-1 w-full rounded-md border border-[#14182b]/15 bg-white px-3 py-2.5 text-sm text-[#14182b] outline-none focus:border-[#3b82f6]"
                    />
                  </label>
                </div>
              </div>
            )}

            {method === "netbanking" && (
              <label className="block">
                <span className="text-sm text-[#6b6f80]">Select Bank</span>
                <select className="mt-1 w-full rounded-md border border-[#14182b]/15 bg-white px-3 py-2.5 text-sm text-[#14182b] outline-none focus:border-[#3b82f6]">
                  <option>HDFC Bank</option>
                  <option>ICICI Bank</option>
                  <option>State Bank of India</option>
                  <option>Axis Bank</option>
                </select>
              </label>
            )}

            {method === "wallet" && (
              <label className="block">
                <span className="text-sm text-[#6b6f80]">Select Wallet</span>
                <select className="mt-1 w-full rounded-md border border-[#14182b]/15 bg-white px-3 py-2.5 text-sm text-[#14182b] outline-none focus:border-[#3b82f6]">
                  <option>Paytm</option>
                  <option>PhonePe</option>
                  <option>Amazon Pay</option>
                </select>
              </label>
            )}

            <Link href="/onboarding/success" className="block mt-6">
              <Button fullWidth size="lg">Pay ₹999</Button>
            </Link>
            <p className="mt-3 flex items-center justify-center gap-1.5 text-[11px] text-[#6b6f80]">
              <ShieldCheckIcon size={12} /> 256-bit encrypted · PCI-DSS compliant
            </p>
          </Card>

          <Card>
            <h3 className="font-serif text-sm font-semibold text-ink mb-4">Order Summary</h3>
            <div className="space-y-3 text-sm">
              <div className="flex justify-between text-ink-60">
                <span>Premium Plan</span>
                <span className="font-mono text-ink">₹999</span>
              </div>
              <div className="flex justify-between text-ink-60">
                <span>GST (18%)</span>
                <span className="font-mono text-ink">₹179.82</span>
              </div>
              <div className="border-t border-ink-60/15 pt-3 flex justify-between font-semibold text-ink">
                <span>Total</span>
                <span className="font-mono">₹1,178.82</span>
              </div>
            </div>
          </Card>
        </div>
      </div>
    </main>
  );
}
