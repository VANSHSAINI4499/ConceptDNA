import Link from "next/link";
import Button from "@/components/Button";
import { LockIcon, ShieldCheckIcon, FileTextIcon, BrainIcon, TrendingUpIcon, TargetIcon } from "@/components/Icons";

const FEATURES = [
  { icon: FileTextIcon, label: "Unlimited Tests" },
  { icon: BrainIcon, label: "AI Deep Analysis" },
  { icon: TrendingUpIcon, label: "NEET Prediction" },
  { icon: TargetIcon, label: "Personalized Learning" },
];

// Reached from student/layout.tsx whenever plan_status !== "active" — the
// frontend mirror of the backend's require_active_plan gate (app/core/
// security.py), never the only thing blocking access. ?reason=expired
// distinguishes "your access lapsed" from "you've never purchased a plan,"
// per Phase-Prompts.md Phase 3's exact required copy for the expired case.
export default async function AccessRestrictedPage({
  searchParams,
}: {
  searchParams: Promise<{ reason?: string }>;
}) {
  const { reason } = await searchParams;
  const expired = reason === "expired";

  return (
    <main className="chrome-scope min-h-screen bg-paper flex flex-col items-center justify-center px-4 py-16 text-center">
      <div className="relative mx-auto mb-8 h-28 w-28 flex items-center justify-center">
        <div className="absolute inset-0 rounded-full bg-helix/15 blur-2xl" />
        <ShieldCheckIcon size={72} className="text-helix relative" />
        <span className="absolute h-9 w-9 rounded-full bg-paper border border-white/15 flex items-center justify-center text-white">
          <LockIcon size={16} />
        </span>
      </div>

      <h1 className="font-serif text-2xl md:text-3xl font-bold text-white">
        {expired ? "Your access has expired" : "Premium Access Required"}
      </h1>
      <p className="mt-3 max-w-md text-sm text-ink-60 leading-relaxed">
        {expired
          ? "Your access has expired. Please renew your plan to continue."
          : "You need to purchase a plan to access your dashboard and all premium features."}
      </p>

      <div className="mt-9 flex flex-wrap items-center justify-center gap-4">
        {FEATURES.map((f) => (
          <div key={f.label} className="flex flex-col items-center gap-2 w-20">
            <span className="h-11 w-11 rounded-lg bg-white/5 border border-white/10 flex items-center justify-center text-helix">
              <f.icon size={18} />
            </span>
            <span className="text-[10px] text-ink-60 leading-snug">{f.label}</span>
          </div>
        ))}
      </div>

      <Link href="/onboarding/plans" className="block mt-10">
        <Button size="lg">{expired ? "Renew Plan" : "View Plans & Enroll"}</Button>
      </Link>
      <Link href="/login" className="block mt-4 text-sm text-ink-60 hover:text-white transition-colors">
        Login
      </Link>
    </main>
  );
}
