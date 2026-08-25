"use client";

import Link from "next/link";
import { useState } from "react";
import { Card } from "@/components/Card";
import Button from "@/components/Button";
import { CheckIcon } from "@/components/Icons";
import type { PlanResponse } from "@conceptdna/shared-types";

export default function ChoosePlanClient({ plans }: { plans: PlanResponse[] }) {
  const popularCode = plans.length > 1 ? plans[Math.floor(plans.length / 2)]?.code : plans[0]?.code;
  const [selected, setSelected] = useState(popularCode ?? "");

  return (
    <main className="min-h-screen py-16 px-4">
      <div className="mx-auto max-w-5xl text-center mb-12">
        <span className="text-xs font-semibold text-helix uppercase tracking-wide">Step 2 of 3</span>
        <h1 className="font-serif text-3xl font-bold text-ink mt-2">Choose your plan</h1>
        <p className="mt-2 text-ink-60">Cancel anytime. Every plan starts with a free Demo Test.</p>
      </div>

      {plans.length === 0 ? (
        <p className="text-center text-sm text-ink-60">Plans aren&apos;t available right now — please check back shortly.</p>
      ) : (
        <>
          <div className="mx-auto max-w-5xl grid grid-cols-1 md:grid-cols-3 gap-6">
            {plans.map((plan) => {
              const isSelected = selected === plan.code;
              const isPopular = plan.code === popularCode;
              return (
                <Card
                  key={plan.code}
                  onClick={() => setSelected(plan.code)}
                  variant="interactive"
                  className={`relative cursor-pointer flex flex-col ${
                    isSelected ? "border-helix ring-2 ring-helix/30" : ""
                  } ${isPopular ? "md:-translate-y-2" : ""}`}
                >
                  {isPopular && (
                    <span
                      className="absolute -top-3 left-1/2 -translate-x-1/2 rounded-full px-3 py-1 text-[11px] font-semibold text-white shadow-sm"
                      style={{ background: "var(--gradient-brand)" }}
                    >
                      Most Popular
                    </span>
                  )}
                  <h3 className="font-serif text-lg font-semibold text-ink mt-2">{plan.name}</h3>
                  <div className="mt-3 flex items-baseline gap-1">
                    <span className="font-mono text-3xl font-bold text-ink">₹{plan.price_inr}</span>
                    <span className="text-xs text-ink-60">/ {plan.validity_days} days</span>
                  </div>
                  <ul className="mt-6 space-y-3 flex-1">
                    {plan.features.map((f) => (
                      <li key={f} className="flex items-start gap-2.5 text-sm text-ink-60">
                        <CheckIcon size={15} className="text-helix shrink-0 mt-0.5" />
                        <span>{f}</span>
                      </li>
                    ))}
                  </ul>
                  <div className="mt-6">
                    <span
                      className={`block w-full text-center rounded-md py-2.5 text-sm font-medium transition-colors ${
                        isSelected ? "text-white bg-helix" : "border border-ink-60/25 text-ink"
                      }`}
                    >
                      {isSelected ? "Selected" : "Select"}
                    </span>
                  </div>
                </Card>
              );
            })}
          </div>

          <div className="mx-auto max-w-5xl mt-10 flex justify-center">
            <Link href={`/onboarding/checkout?plan=${selected}`}>
              <Button size="lg">Continue to Checkout →</Button>
            </Link>
          </div>
        </>
      )}
    </main>
  );
}
