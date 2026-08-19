import AdminStubPage from "@/components/admin/AdminStubPage";
import { ShieldCheckIcon } from "@/components/Icons";

export default function RolesPermissionsPage() {
  return (
    <AdminStubPage
      title="Roles &amp; Permissions"
      subtitle="Fine-grained access control beyond the Student/Admin split."
      icon={<ShieldCheckIcon size={22} />}
      description="Only Student and Admin roles exist today — granular permissions and a Super Admin tier are explicit non-goals for now (see PRD.md)."
    />
  );
}
