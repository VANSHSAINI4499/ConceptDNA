import { requireAdmin } from "@/lib/require-admin";
import { listAnnouncements, listBatches, listPlans } from "@/lib/api";
import PageHeader from "@/components/admin/PageHeader";
import AnnouncementsClient from "./announcements-client";

export default async function AnnouncementsPage() {
  const { accessToken } = await requireAdmin();
  const [announcements, batches, plans] = await Promise.all([
    listAnnouncements(accessToken, { page_size: 50 }),
    listBatches(accessToken, { is_active: true, page_size: 100 }),
    listPlans(),
  ]);

  return (
    <main className="mx-auto w-full max-w-4xl flex-1 px-4 py-12">
      <PageHeader title="Announcements" subtitle="Banners shown on the student dashboard, targeted and scheduled." />
      <div className="mt-8">
        <AnnouncementsClient
          accessToken={accessToken}
          initialAnnouncements={announcements.items}
          batches={batches.items}
          plans={plans}
        />
      </div>
    </main>
  );
}
