import AdminStubPage from "@/components/admin/AdminStubPage";
import { SettingsIcon } from "@/components/Icons";

export default function AdminSettingsPage() {
  return (
    <AdminStubPage
      title="Settings"
      subtitle="Platform-wide configuration."
      icon={<SettingsIcon size={22} />}
      description="General platform settings aren't wired to a real config store yet."
    />
  );
}
