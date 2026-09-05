"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  HomeIcon,
  BarChartIcon,
  UsersIcon,
  LayersIcon,
  FileTextIcon,
  ZapIcon,
  BookOpenIcon,
  SparklesIcon,
  BrainIcon,
  TargetIcon,
  MegaphoneIcon,
  TicketIcon,
  BellIcon,
  CreditCardIcon,
  DollarSignIcon,
  TagIcon,
  UserIcon,
  ShieldCheckIcon,
  ClipboardListIcon,
  SettingsIcon,
  AlertTriangleIcon,
} from "@/components/Icons";
import { canAccess, type AdminModule } from "@/lib/admin-permissions";
import type { ProfileResponse } from "@/lib/api";

interface AdminSidebarProps {
  adminName?: string;
  role?: ProfileResponse["role"];
}

interface NavItem {
  href: string;
  label: string;
  icon: React.FC<{ size?: number; className?: string }>;
  module: AdminModule;
}

interface NavGroup {
  label: string;
  items: NavItem[];
}

const NAV_GROUPS: NavGroup[] = [
  {
    label: "Overview",
    items: [
      { href: "/admin", label: "Dashboard", icon: HomeIcon, module: "dashboard" },
      { href: "/admin/overview", label: "Analytics", icon: BarChartIcon, module: "analytics" },
    ],
  },
  {
    label: "Students",
    items: [
      { href: "/admin/students", label: "Students", icon: UsersIcon, module: "students" },
      { href: "/admin/consent-review", label: "Consent Review", icon: ShieldCheckIcon, module: "consent-review" },
      { href: "/admin/batches", label: "Batches", icon: LayersIcon, module: "batches" },
      { href: "/admin/enrollments", label: "Enrollments", icon: UserIcon, module: "enrollments" },
    ],
  },
  {
    label: "Tests",
    items: [
      { href: "/admin/test-library", label: "Test Library", icon: FileTextIcon, module: "test-library" },
      { href: "/admin/create-test", label: "Create Test", icon: ZapIcon, module: "create-test" },
      { href: "/admin/live-tests", label: "Live Tests", icon: ZapIcon, module: "live-tests" },
      { href: "/admin/analytics", label: "Test Analytics", icon: BarChartIcon, module: "test-analytics" },
    ],
  },
  {
    label: "Questions",
    items: [
      { href: "/admin/question-bank", label: "Question Bank", icon: BookOpenIcon, module: "question-bank" },
      {
        href: "/admin/question-papers",
        label: "Question Paper + Answer Key",
        icon: FileTextIcon,
        module: "question-papers",
      },
      {
        href: "/admin/ai-question-studio",
        label: "AI Question Studio",
        icon: SparklesIcon,
        module: "ai-question-studio",
      },
      { href: "/admin/questions", label: "Review Queue", icon: TargetIcon, module: "review-queue" },
      {
        href: "/admin/question-analytics",
        label: "Question Analytics",
        icon: BarChartIcon,
        module: "question-analytics",
      },
      { href: "/admin/uploads", label: "Uploads", icon: FileTextIcon, module: "uploads" },
      { href: "/admin/bulk-approve", label: "Bulk Approve", icon: ShieldCheckIcon, module: "bulk-approve" },
      {
        href: "/admin/integrity-review",
        label: "Integrity Review",
        icon: ShieldCheckIcon,
        module: "integrity-review",
      },
      { href: "/admin/jobs/failed", label: "Failed Jobs", icon: AlertTriangleIcon, module: "failed-jobs" },
    ],
  },
  {
    label: "Intelligence",
    items: [
      { href: "/admin/ai-analysis", label: "AI Analysis", icon: BrainIcon, module: "ai-analysis" },
      { href: "/admin/adaptive-engine", label: "Adaptive Engine", icon: ZapIcon, module: "adaptive-engine" },
      { href: "/admin/recommendations", label: "Recommendations", icon: TargetIcon, module: "recommendations" },
    ],
  },
  {
    label: "Content",
    items: [
      { href: "/admin/study-material", label: "Study Material", icon: BookOpenIcon, module: "study-material" },
      { href: "/admin/subjects", label: "Subjects", icon: LayersIcon, module: "subjects" },
      { href: "/admin/chapters", label: "Chapters", icon: LayersIcon, module: "chapters" },
    ],
  },
  {
    label: "Communication",
    items: [
      { href: "/admin/notifications", label: "Notifications", icon: BellIcon, module: "notifications" },
      { href: "/admin/announcements", label: "Announcements", icon: MegaphoneIcon, module: "announcements" },
      { href: "/admin/support-tickets", label: "Support Tickets", icon: TicketIcon, module: "support-tickets" },
    ],
  },
  {
    label: "Business",
    items: [
      { href: "/admin/subscriptions", label: "Subscriptions", icon: CreditCardIcon, module: "subscriptions" },
      { href: "/admin/payments", label: "Payments", icon: DollarSignIcon, module: "payments" },
      { href: "/admin/coupons", label: "Coupons", icon: TagIcon, module: "coupons" },
    ],
  },
  {
    label: "System",
    items: [
      { href: "/admin/admin-users", label: "Admin Users", icon: UsersIcon, module: "admin-users" },
      {
        href: "/admin/roles-permissions",
        label: "Roles & Permissions",
        icon: ShieldCheckIcon,
        module: "roles-permissions",
      },
      { href: "/admin/audit-logs", label: "Audit Logs", icon: ClipboardListIcon, module: "audit-logs" },
      { href: "/admin/system-health", label: "System Health", icon: SettingsIcon, module: "system-health" },
      { href: "/admin/settings", label: "Settings", icon: SettingsIcon, module: "settings" },
    ],
  },
];

export default function AdminSidebar({ adminName = "Admin", role = "admin" }: AdminSidebarProps) {
  const pathname = usePathname();
  const visibleGroups = NAV_GROUPS.map((group) => ({
    ...group,
    items: group.items.filter((item) => canAccess(role, item.module)),
  })).filter((group) => group.items.length > 0);

  // "/admin" itself only matches exactly (every other route also starts with
  // it). Everything else matches on a full path segment — startsWith alone
  // would wrongly light up "/admin/upload" for a visit to "/admin/uploads/…".
  function isActive(href: string) {
    if (href === "/admin") return pathname === "/admin";
    return pathname === href || pathname.startsWith(`${href}/`);
  }

  return (
    <aside className="hidden md:flex w-64 shrink-0 border-r border-white/10 bg-[#0a0e1f] sticky top-0 h-screen flex-col justify-between select-none">
      <div className="min-h-0 flex-1 overflow-y-auto px-4 py-6">
        <Link href="/admin" className="block mb-6 px-2">
          <h1 className="font-serif text-lg font-bold tracking-tight text-white">
            Concept<span className="text-helix">DNA</span>
          </h1>
          <p className="text-[10px] text-white/50 tracking-wider uppercase mt-0.5 font-mono">Admin Panel</p>
        </Link>

        <nav className="space-y-5">
          {visibleGroups.map((group) => (
            <div key={group.label}>
              <h2 className="px-2 mb-1.5 text-[10px] font-mono font-semibold uppercase tracking-wider text-white/35">
                {group.label}
              </h2>
              <div className="space-y-0.5">
                {group.items.map((item) => {
                  const active = isActive(item.href);
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      className={`flex items-center gap-2.5 px-2 py-1.5 rounded-md text-[13px] font-medium transition-colors ${
                        active ? "bg-white/10 text-white font-semibold" : "text-white/55 hover:text-white hover:bg-white/5"
                      }`}
                    >
                      <item.icon size={14} />
                      <span className="truncate">{item.label}</span>
                    </Link>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>
      </div>
      <div className="border-t border-white/10 p-4">
        <div className="text-sm font-medium text-white truncate">{adminName}</div>
        <span className="text-[11px] text-white/45">Admin session</span>
      </div>
    </aside>
  );
}
