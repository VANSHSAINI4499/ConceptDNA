import { requireAdmin } from "@/lib/require-admin";
import { listBatches, listNotificationTemplates, listNotifications } from "@/lib/api";
import PageHeader from "@/components/admin/PageHeader";
import NotificationsClient from "./notifications-client";

export default async function NotificationsPage() {
  const { accessToken } = await requireAdmin();
  const [templates, log, batches] = await Promise.all([
    listNotificationTemplates(accessToken),
    listNotifications(accessToken, { page_size: 20 }),
    listBatches(accessToken, { is_active: true, page_size: 100 }),
  ]);

  return (
    <main className="mx-auto w-full max-w-4xl flex-1 px-4 py-12">
      <PageHeader title="Notifications" subtitle="Send a real notification to a student, a batch, or everyone." />
      <div className="mt-8">
        <NotificationsClient
          accessToken={accessToken}
          initialTemplates={templates}
          initialLog={log.items}
          batches={batches.items}
        />
      </div>
    </main>
  );
}
