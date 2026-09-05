import { requireAdmin } from "@/lib/require-admin";
import { listAdminUsers } from "@/lib/api";
import PageHeader from "@/components/admin/PageHeader";
import AdminUsersClient from "./admin-users-client";

export default async function AdminUsersPage() {
  const { accessToken } = await requireAdmin();
  const admins = await listAdminUsers(accessToken);

  return (
    <main className="mx-auto w-full max-w-4xl flex-1 px-4 py-12">
      <PageHeader title="Admin Users" subtitle="Every account with admin access to this platform." />
      <div className="mt-8">
        <AdminUsersClient accessToken={accessToken} initialAdmins={admins} />
      </div>
    </main>
  );
}
