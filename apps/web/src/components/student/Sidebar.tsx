"use client";

import { useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { createClient } from "@/lib/supabase/client";
import Badge from "@/components/Badge";
import {
  HomeIcon,
  FileTextIcon,
  ZapIcon,
  BarChartIcon,
  BrainIcon,
  BookOpenIcon,
  TrendingUpIcon,
  XCircleIcon,
  BookmarkIcon,
  TrophyIcon,
  CreditCardIcon,
  SettingsIcon,
  LogOutIcon,
  MenuIcon,
  XIcon,
  TargetIcon,
} from "@/components/Icons";

interface SidebarProps {
  studentName?: string;
  studentEmail?: string;
  isMinor?: boolean;
  consentStatus?: "pending" | "verified" | "rejected" | null;
}

const NAV_ITEMS = [
  { href: "/student", label: "Home", icon: HomeIcon },
  { href: "/student/tests", label: "Tests", icon: FileTextIcon },
  { href: "/student/practice", label: "Practice", icon: ZapIcon },
  { href: "/student/performance", label: "Performance", icon: BarChartIcon },
  { href: "/student/learning-analysis", label: "Learning Analysis", icon: BrainIcon },
  { href: "/student/recovery", label: "Recovery Plan", icon: TargetIcon },
  { href: "/student/study-material", label: "Study Material", icon: BookOpenIcon },
  { href: "/student/progress", label: "Progress", icon: TrendingUpIcon },
  { href: "/student/mistake-book", label: "Mistake Book", icon: XCircleIcon },
  { href: "/student/bookmarks", label: "Bookmarks", icon: BookmarkIcon },
  { href: "/student/achievements", label: "Achievements", icon: TrophyIcon },
  { href: "/student/my-plan", label: "My Plan", icon: CreditCardIcon },
];

// "Settings" reuses the existing real Profile page — the reference sidebar has no
// separate "Profile" item, "Settings" is where account details live.
const FOOTER_NAV_ITEMS = [{ href: "/student/profile", label: "Settings", icon: SettingsIcon }];

export default function Sidebar({
  studentName = "Student",
  studentEmail,
  isMinor,
  consentStatus,
}: SidebarProps) {
  const pathname = usePathname();
  const router = useRouter();
  const [mobileOpen, setMobileOpen] = useState<boolean>(false);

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

  function isActiveHref(href: string) {
    return href === "/student" ? pathname === "/student" : pathname.startsWith(href);
  }

  return (
    <>
      {/* Mobile Top Header (screens < md) */}
      <div className="chrome-scope md:hidden flex items-center justify-between px-4 py-3 bg-paper border-b border-ink-60/20 sticky top-0 z-30">
        <Link href="/student" className="flex items-center gap-2">
          <span className="font-serif text-lg font-bold text-ink">
            Concept<span className="text-helix">DNA</span>
          </span>
        </Link>
        <button
          type="button"
          onClick={() => setMobileOpen((prev) => !prev)}
          className="p-2 text-ink-60 hover:text-ink focus:outline-hidden"
          aria-label="Toggle Navigation Menu"
        >
          {mobileOpen ? <XIcon size={20} /> : <MenuIcon size={20} />}
        </button>
      </div>

      {/* Mobile Slide-Out Backdrop & Menu */}
      {mobileOpen && (
        <div className="md:hidden fixed inset-0 z-40 flex">
          {/* Backdrop */}
          <div
            className="fixed inset-0 bg-black/40 backdrop-blur-xs transition-opacity"
            onClick={() => setMobileOpen(false)}
          />

          {/* Drawer content */}
          <div className="chrome-scope relative z-50 w-72 max-w-xs bg-paper h-full flex flex-col justify-between p-6 shadow-xl border-r border-ink-60/20 overflow-y-auto">
            <div>
              <div className="mb-6 flex items-center justify-between">
                <Link href="/student" onClick={() => setMobileOpen(false)}>
                  <h2 className="font-serif text-xl font-bold text-ink">
                    Concept<span className="text-helix">DNA</span>
                  </h2>
                  <p className="text-xs text-ink-60 font-mono uppercase tracking-wider">
                    Student Portal
                  </p>
                </Link>
                <button
                  type="button"
                  onClick={() => setMobileOpen(false)}
                  className="text-ink-60 hover:text-ink"
                >
                  <XIcon size={18} />
                </button>
              </div>

              <nav className="space-y-1">
                {NAV_ITEMS.map((item) => {
                  const isActive = isActiveHref(item.href);
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      onClick={() => setMobileOpen(false)}
                      className={`flex items-center gap-3 px-3 py-2.5 rounded-md text-sm font-medium transition-colors ${
                        isActive
                          ? "bg-helix/10 text-helix font-semibold"
                          : "text-ink-60 hover:text-ink hover:bg-ink-60/5"
                      }`}
                    >
                      <item.icon size={16} />
                      <span>{item.label}</span>
                    </Link>
                  );
                })}
              </nav>
            </div>

            <div className="border-t border-ink-60/20 pt-4 mt-6">
              {FOOTER_NAV_ITEMS.map((item) => (
                <Link
                  key={item.href}
                  href={item.href}
                  onClick={() => setMobileOpen(false)}
                  className={`flex items-center gap-3 px-3 py-2.5 rounded-md text-sm font-medium transition-colors ${
                    isActiveHref(item.href)
                      ? "bg-helix/10 text-helix font-semibold"
                      : "text-ink-60 hover:text-ink hover:bg-ink-60/5"
                  }`}
                >
                  <item.icon size={16} />
                  <span>{item.label}</span>
                </Link>
              ))}
              <button
                type="button"
                onClick={handleSignOut}
                className="w-full flex items-center gap-3 px-3 py-2.5 rounded-md text-sm font-medium text-ink-60 hover:text-ink hover:bg-ink-60/5 transition-colors"
              >
                <LogOutIcon size={16} />
                <span>Logout</span>
              </button>
              <div className="mt-3 px-3">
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
            </div>
          </div>
        </div>
      )}

      {/* Desktop Sidebar (md+) */}
      <aside className="chrome-scope hidden md:flex w-64 shrink-0 border-r border-ink-60/20 bg-paper sticky top-0 h-screen flex-col justify-between p-6 select-none">
        <div className="min-h-0 flex-1 overflow-y-auto">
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
              const isActive = isActiveHref(item.href);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`flex items-center gap-3 px-3 py-2 rounded-md text-sm font-medium transition-colors ${
                    isActive
                      ? "bg-helix/10 text-helix font-semibold"
                      : "text-ink-60 hover:text-ink hover:bg-ink-60/5"
                  }`}
                >
                  <item.icon size={16} />
                  <span>{item.label}</span>
                </Link>
              );
            })}
          </nav>
        </div>

        {/* Settings / Logout / Profile & Footer */}
        <div className="border-t border-ink-60/20 pt-4 mt-6">
          <nav className="space-y-1 mb-3">
            {FOOTER_NAV_ITEMS.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-3 px-3 py-2 rounded-md text-sm font-medium transition-colors ${
                  isActiveHref(item.href)
                    ? "bg-helix/10 text-helix font-semibold"
                    : "text-ink-60 hover:text-ink hover:bg-ink-60/5"
                }`}
              >
                <item.icon size={16} />
                <span>{item.label}</span>
              </Link>
            ))}
            <button
              type="button"
              onClick={handleSignOut}
              className="w-full flex items-center gap-3 px-3 py-2 rounded-md text-sm font-medium text-ink-60 hover:text-ink hover:bg-ink-60/5 transition-colors"
            >
              <LogOutIcon size={16} />
              <span>Logout</span>
            </button>
          </nav>
          <div className="pt-2 px-3">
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
        </div>
      </aside>
    </>
  );
}
