"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

interface AdminSidebarProps {
  adminName?: string;
}

const NAV_ITEMS = [
  { href: "/admin", label: "Dashboard", icon: "⌂" },
  { href: "/admin/students", label: "Students", icon: "🎓" },
  { href: "/admin/create-test", label: "Create Test", icon: "🧪" },
  { href: "/admin/questions", label: "Review Queue", icon: "🔍" },
  { href: "/admin/uploads", label: "Uploads", icon: "📤" },
  { href: "/admin/analytics", label: "Analytics", icon: "📊" },
  { href: "/admin/integrity-review", label: "Integrity Review", icon: "🛡" },
  { href: "/admin/system-health", label: "System Health", icon: "⚙" },
];

export default function AdminSidebar({ adminName = "Admin" }: AdminSidebarProps) {
  const pathname = usePathname();

  return (
    <aside className="hidden md:flex w-60 shrink-0 border-r border-white/10 bg-[#0a0e1f] min-h-screen flex-col justify-between p-6 select-none">
      <div>
        <Link href="/admin" className="block mb-8">
          <h1 className="font-serif text-lg font-bold tracking-tight text-white">
            Concept<span className="text-helix">DNA</span>
          </h1>
          <p className="text-[10px] text-white/50 tracking-wider uppercase mt-0.5 font-mono">Admin Panel</p>
        </Link>
        <nav className="space-y-1">
          {NAV_ITEMS.map((item) => {
            const isActive = item.href === "/admin" ? pathname === "/admin" : pathname.startsWith(item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-3 px-3 py-2 rounded-md text-sm font-medium transition-colors ${
                  isActive ? "bg-white/10 text-white font-semibold" : "text-white/55 hover:text-white hover:bg-white/5"
                }`}
              >
                <span className="text-sm">{item.icon}</span>
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>
      </div>
      <div className="border-t border-white/10 pt-4">
        <div className="text-sm font-medium text-white truncate">{adminName}</div>
        <span className="text-[11px] text-white/45">Admin session</span>
      </div>
    </aside>
  );
}
