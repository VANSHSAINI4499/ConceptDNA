import { requireAdmin } from "@/lib/require-admin";
import AdminSidebar from "@/components/admin/AdminSidebar";

export default async function AdminLayout({ children }: { children: React.ReactNode }) {
  const { profile } = await requireAdmin();

  return (
    <div className="flex min-h-screen bg-paper text-ink antialiased">
      <AdminSidebar adminName={profile.full_name || "Admin"} role={profile.role} />
      <div className="flex-1 flex flex-col min-w-0 overflow-y-auto">{children}</div>
    </div>
  );
}
