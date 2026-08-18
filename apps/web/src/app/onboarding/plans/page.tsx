"use client";

import Link from "next/link";
import { useState } from "react";
import { Card } from "@/components/Card";
import Button from "@/components/Button";
import { CheckIcon } from "@/components/Icons";

interface Plan {
  id: string;
  name: string;
  price: number;
  period: string;
  popular?: boolean;
  features: string[];
}

const PLANS: Plan[] = [
  {
    id: "starter",
    name: "Starter",
    price: 499,
    period: "/ month",
    features: ["5 Full Mock Tests", "Basic performance summary", "Chapter-wise practice"],
  },
  {
    id: "premium",
    name: "Premium",
    price: 999,
    period: "/ month",
    popular: true,
    features: [
      "Unlimited Mock & Practice Tests",
      "Full Learning DNA analysis",
      "Recovery plan & weak-topic drills",
      "AIR Prediction with confidence range",
    ],
  },
  {
    id: "pro",
    name: "Pro",
    price: 1799,
    period: "/ month",
    features: ["Everything in Premium", "AI Mentor Q&A", "Priority doubt support", "Downloadable reports"],
  },
];

export default function ChoosePlanPage() {
  const [selected, setSelected] = useState("premium");

  return (
    <main className="min-h-screen py-16 px-4">
      <div className="mx-auto max-w-5xl text-center mb-12">
        <span className="text-xs font-semibold text-helix uppercase tracking-wide">Step 2 of 3</span>
        <h1 className="font-serif text-3xl font-bold text-ink mt-2">Choose your plan</h1>
        <p className="mt-2 text-ink-60">Cancel anytime. Every plan starts with a free Diagnostic Test.</p>
      </div>

      <div className="mx-auto max-w-5xl grid grid-cols-1 md:grid-cols-3 gap-6">
        {PLANS.map((plan) => {
          const isSelected = selected === plan.id;
          return (
            <Card
              key={plan.id}
              onClick={() => setSelected(plan.id)}
              variant="interactive"
              className={`relative cursor-pointer flex flex-col ${
                isSelected ? "border-helix ring-2 ring-helix/30" : ""
              } ${plan.popular ? "md:-translate-y-2" : ""}`}
            >
              {plan.popular && (
                <span
                  className="absolute -top-3 left-1/2 -translate-x-1/2 rounded-full px-3 py-1 text-[11px] font-semibold text-white shadow-sm"
                  style={{ background: "var(--gradient-brand)" }}
                >
                  Most Popular
                </span>
              )}
              <h3 className="font-serif text-lg font-semibold text-ink mt-2">{plan.name}</h3>
              <div className="mt-3 flex items-baseline gap-1">
                <span className="font-mono text-3xl font-bold text-ink">₹{plan.price}</span>
                <span className="text-xs text-ink-60">{plan.period}</span>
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
        <Link href="/onboarding/checkout">
          <Button size="lg">Continue to Checkout →</Button>
        </Link>
      </div>
    </main>
  );
}
