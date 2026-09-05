import { requireAdmin } from "@/lib/require-admin";
import { getPlatformSettings } from "@/lib/api";
import PageHeader from "@/components/admin/PageHeader";
import SettingsClient from "./settings-client";

export default async function AdminSettingsPage() {
  const { accessToken } = await requireAdmin();
  const settings = await getPlatformSettings(accessToken);

  return (
    <main className="mx-auto w-full max-w-3xl flex-1 px-4 py-12">
      <PageHeader title="Settings" subtitle="Platform-wide configuration, persisted in the database." />
      <div className="mt-8">
        <SettingsClient accessToken={accessToken} initialSettings={settings} />
      </div>
    </main>
  );
}
