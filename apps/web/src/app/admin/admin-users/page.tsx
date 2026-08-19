import AdminStubPage from "@/components/admin/AdminStubPage";
import { UsersIcon } from "@/components/Icons";

export default function AdminUsersPage() {
  return (
    <AdminStubPage
      title="Admin Users"
      subtitle="Every account with admin access to this platform."
      icon={<UsersIcon size={22} />}
      description="Admin is deliberately not self-serve (per Rules.md) — accounts are provisioned server-side via scripts/create_admin.py. A management UI for that isn't built yet."
    />
  );
}
