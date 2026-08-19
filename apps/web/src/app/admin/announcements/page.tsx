import AdminStubPage from "@/components/admin/AdminStubPage";
import { MegaphoneIcon } from "@/components/Icons";

export default function AnnouncementsPage() {
  return (
    <AdminStubPage
      title="Announcements"
      subtitle="Platform-wide announcements shown to every student."
      icon={<MegaphoneIcon size={22} />}
      description="Broadcast announcements aren't wired to a real endpoint yet — targeted notices to a segment are available today."
      actionLabel="Send a Notification"
      actionHref="/admin/notifications"
    />
  );
}
