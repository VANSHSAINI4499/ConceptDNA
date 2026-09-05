import { requireAdmin } from "@/lib/require-admin";
import { getMyPermissions } from "@/lib/api";
import AdminSidebar from "@/components/admin/AdminSidebar";

export default async function AdminLayout({ children }: { children: React.ReactNode }) {
  const { profile, accessToken } = await requireAdmin();
  // Real Roles & Permissions lookup (Phase 12) — falls back to nothing
  // visible (never to "show everything") if the call ever fails, so a
  // transient error can't silently widen access.
  const permissions = await getMyPermissions(accessToken).catch(() => ({ role: profile.role, permission_keys: [] }));

  return (
    <div className="flex min-h-screen bg-paper text-ink antialiased">
      <AdminSidebar adminName={profile.full_name || "Admin"} permittedModules={permissions.permission_keys} />
      <div className="flex-1 flex flex-col min-w-0 overflow-y-auto">{children}</div>
    </div>
  );
}
