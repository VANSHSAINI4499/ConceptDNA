import Link from "next/link";
import { Card } from "@/components/Card";
import Button from "@/components/Button";
import { CheckIcon } from "@/components/Icons";

const UNLOCKED = [
  "Unlimited Mock & Practice Tests",
  "Full Learning DNA analysis",
  "Recovery plan & weak-topic drills",
  "AIR Prediction with confidence range",
];

export default function PurchaseSuccessPage() {
  return (
    <main className="min-h-screen flex items-center justify-center px-4 py-16">
      <Card className="max-w-md w-full text-center" padding="lg">
        <div className="mx-auto h-16 w-16 rounded-full flex items-center justify-center text-white mb-6 bg-emerald-500">
          <CheckIcon size={28} />
        </div>
        <h1 className="font-serif text-2xl font-bold text-ink">Purchase successful</h1>
        <p className="mt-2 text-sm text-ink-60">
          You&apos;re enrolled in the Premium plan. A receipt has been sent to your email.
        </p>

        <div className="mt-8 text-left rounded-lg border border-ink-60/15 p-5">
          <h3 className="text-xs font-semibold text-ink uppercase tracking-wide mb-3">Unlocked features</h3>
          <ul className="space-y-2.5">
            {UNLOCKED.map((f) => (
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
