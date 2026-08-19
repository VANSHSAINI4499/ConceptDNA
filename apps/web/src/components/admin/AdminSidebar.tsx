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

interface AdminSidebarProps {
  adminName?: string;
}

interface NavItem {
  href: string;
  label: string;
  icon: React.FC<{ size?: number; className?: string }>;
}

interface NavGroup {
  label: string;
  items: NavItem[];
}

const NAV_GROUPS: NavGroup[] = [
  {
    label: "Overview",
    items: [
      { href: "/admin", label: "Dashboard", icon: HomeIcon },
      { href: "/admin/overview", label: "Analytics", icon: BarChartIcon },
    ],
  },
  {
    label: "Students",
    items: [
      { href: "/admin/students", label: "Students", icon: UsersIcon },
      { href: "/admin/consent-review", label: "Consent Review", icon: ShieldCheckIcon },
      { href: "/admin/batches", label: "Batches", icon: LayersIcon },
      { href: "/admin/enrollments", label: "Enrollments", icon: UserIcon },
    ],
  },
  {
    label: "Tests",
    items: [
      { href: "/admin/test-library", label: "Test Library", icon: FileTextIcon },
      { href: "/admin/create-test", label: "Create Test", icon: ZapIcon },
      { href: "/admin/live-tests", label: "Live Tests", icon: ZapIcon },
      { href: "/admin/analytics", label: "Test Analytics", icon: BarChartIcon },
    ],
  },
  {
    label: "Questions",
    items: [
      { href: "/admin/question-bank", label: "Question Bank", icon: BookOpenIcon },
      { href: "/admin/ai-question-studio", label: "AI Question Studio", icon: SparklesIcon },
      { href: "/admin/questions", label: "Review Queue", icon: TargetIcon },
      { href: "/admin/question-analytics", label: "Question Analytics", icon: BarChartIcon },
      { href: "/admin", label: "Uploads", icon: FileTextIcon },
      { href: "/admin/bulk-approve", label: "Bulk Approve", icon: ShieldCheckIcon },
      { href: "/admin/integrity-review", label: "Integrity Review", icon: ShieldCheckIcon },
      { href: "/admin/jobs/failed", label: "Failed Jobs", icon: AlertTriangleIcon },
    ],
  },
  {
    label: "Intelligence",
    items: [
      { href: "/admin/ai-analysis", label: "AI Analysis", icon: BrainIcon },
      { href: "/admin/adaptive-engine", label: "Adaptive Engine", icon: ZapIcon },
      { href: "/admin/recommendations", label: "Recommendations", icon: TargetIcon },
    ],
  },
  {
    label: "Content",
    items: [
      { href: "/admin/study-material", label: "Study Material", icon: BookOpenIcon },
      { href: "/admin/subjects", label: "Subjects", icon: LayersIcon },
      { href: "/admin/chapters", label: "Chapters", icon: LayersIcon },
    ],
  },
  {
    label: "Communication",
    items: [
      { href: "/admin/notifications", label: "Notifications", icon: BellIcon },
      { href: "/admin/announcements", label: "Announcements", icon: MegaphoneIcon },
      { href: "/admin/support-tickets", label: "Support Tickets", icon: TicketIcon },
    ],
  },
  {
    label: "Business",
    items: [
      { href: "/admin/subscriptions", label: "Subscriptions", icon: CreditCardIcon },
      { href: "/admin/payments", label: "Payments", icon: DollarSignIcon },
      { href: "/admin/coupons", label: "Coupons", icon: TagIcon },
    ],
  },
  {
    label: "System",
    items: [
      { href: "/admin/admin-users", label: "Admin Users", icon: UsersIcon },
      { href: "/admin/roles-permissions", label: "Roles & Permissions", icon: ShieldCheckIcon },
      { href: "/admin/audit-logs", label: "Audit Logs", icon: ClipboardListIcon },
      { href: "/admin/system-health", label: "System Health", icon: SettingsIcon },
      { href: "/admin/settings", label: "Settings", icon: SettingsIcon },
    ],
  },
];

export default function AdminSidebar({ adminName = "Admin" }: AdminSidebarProps) {
  const pathname = usePathname();

  function isActive(href: string) {
    return href === "/admin" ? pathname === "/admin" : pathname.startsWith(href);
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
          {NAV_GROUPS.map((group) => (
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
