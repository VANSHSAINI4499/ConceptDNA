"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { createClient } from "@/lib/supabase/client";
import Badge from "@/components/Badge";

interface SidebarProps {
  studentName?: string;
  studentEmail?: string;
  isMinor?: boolean;
  consentStatus?: "pending" | "verified" | "rejected" | null;
}

const NAV_ITEMS = [
  { href: "/student", label: "Dashboard", icon: "⌂" },
  { href: "/student/practice", label: "Practice", icon: "⚡" },
  { href: "/student/tests", label: "Tests", icon: "📝" },
  { href: "/student/performance", label: "Performance", icon: "🧬" },
  { href: "/student/history", label: "History", icon: "⏱" },
  { href: "/student/profile", label: "Profile", icon: "👤" },
];

export default function Sidebar({
  studentName = "Student",
  studentEmail,
  isMinor,
  consentStatus,
}: SidebarProps) {
  const pathname = usePathname();
  const router = useRouter();

  async function handleSignOut() {
    const supabase = createClient();
    await supabase.auth.signOut();
    router.push("/login");
    router.refresh();
  }

  const isQuietTestTaking =
    pathname.startsWith("/student/tests/") &&
    !pathname.endsWith("/result") &&
    !pathname.endsWith("/solutions") &&
    pathname !== "/student/tests/new";

  if (isQuietTestTaking) {
    return null;
  }

  return (
    <aside className="w-64 shrink-0 border-r border-ink-60/20 bg-paper min-h-screen flex flex-col justify-between p-6 select-none">
      <div>
        {/* Brand */}
        <div className="mb-8">
          <Link href="/student" className="group block">
            <h1 className="font-serif text-xl font-bold tracking-tight text-ink">
              Concept<span className="text-helix">DNA</span>
            </h1>
            <p className="text-xs text-ink-60 tracking-wider uppercase mt-0.5 font-mono">
              Student Portal
            </p>
          </Link>
        </div>

        {/* Navigation items */}
        <nav className="space-y-1">
          {NAV_ITEMS.map((item) => {
            const isActive =
              item.href === "/student"
                ? pathname === "/student"
                : pathname.startsWith(item.href);

            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-3 px-3 py-2 rounded text-sm font-medium transition-colors ${
                  isActive
                    ? "bg-helix/10 text-helix font-semibold"
                    : "text-ink-60 hover:text-ink hover:bg-ink-60/5"
                }`}
              >
                <span className="font-mono text-base">{item.icon}</span>
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>
      </div>

      {/* Profile & Footer */}
      <div className="border-t border-ink-60/20 pt-4 mt-6">
        <div className="mb-3">
          <div className="text-sm font-medium text-ink truncate">{studentName}</div>
          {studentEmail && (
            <div className="text-xs text-ink-60 truncate font-mono">{studentEmail}</div>
          )}
          {isMinor && consentStatus === "pending" && (
            <div className="mt-2">
              <Badge tone="signal">Consent Pending</Badge>
            </div>
          )}
        </div>
        <button
          type="button"
          onClick={handleSignOut}
          className="text-xs text-ink-60 hover:text-signal transition-colors underline font-medium"
        >
          Sign out
        </button>
      </div>
    </aside>
  );
}
