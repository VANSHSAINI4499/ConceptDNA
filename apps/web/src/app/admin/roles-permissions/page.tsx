import { requireAdmin } from "@/lib/require-admin";
import { getPermissionMatrix } from "@/lib/api";
import PageHeader from "@/components/admin/PageHeader";
import RolesPermissionsClient from "./roles-permissions-client";

export default async function RolesPermissionsPage() {
  const { accessToken } = await requireAdmin();
  const matrix = await getPermissionMatrix(accessToken);

  return (
    <main className="mx-auto w-full max-w-4xl flex-1 px-4 py-12">
      <PageHeader
        title="Roles & Permissions"
        subtitle="Which admin sidebar sections each role can see. Toggling here has a real, immediate effect."
      />
      <div className="mt-8">
        <RolesPermissionsClient accessToken={accessToken} initialMatrix={matrix} />
      </div>
    </main>
  );
}
