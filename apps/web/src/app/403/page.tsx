import Link from "next/link";
import Button from "@/components/Button";
import { LockIcon, ShieldCheckIcon } from "@/components/Icons";

// Reached from lib/require-admin.ts whenever a logged-in Student tries to
// reach /admin/* — distinct from access-restricted/page.tsx, which is the
// billing/plan gate for Students, not a role check. This page never implies
// a purchase would help; the account simply isn't an admin account.
export default function ForbiddenPage() {
  return (
    <main className="chrome-scope min-h-screen bg-paper flex flex-col items-center justify-center px-4 py-16 text-center">
      <div className="relative mx-auto mb-8 h-28 w-28 flex items-center justify-center">
        <div className="absolute inset-0 rounded-full bg-signal/15 blur-2xl" />
        <ShieldCheckIcon size={72} className="text-signal relative" />
        <span className="absolute h-9 w-9 rounded-full bg-paper border border-white/15 flex items-center justify-center text-white">
          <LockIcon size={16} />
        </span>
      </div>

      <h1 className="font-serif text-2xl md:text-3xl font-bold text-white">Access denied</h1>
      <p className="mt-3 max-w-md text-sm text-ink-60 leading-relaxed">
        This account doesn&apos;t have admin access. If you think this is a mistake, contact your
        platform administrator.
      </p>

      <Link href="/dashboard" className="block mt-9">
        <Button size="lg">Go to your dashboard</Button>
      </Link>
      <Link href="/login" className="block mt-4 text-sm text-ink-60 hover:text-white transition-colors">
        Login as a different account
      </Link>
    </main>
  );
}
