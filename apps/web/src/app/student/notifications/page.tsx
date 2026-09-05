import PageContainer from "@/components/student/PageContainer";
import StudentHeader from "@/components/student/StudentHeader";
import { requireStudent } from "@/lib/require-student";
import { listMyNotifications } from "@/lib/api";
import NotificationsInboxClient from "./notifications-inbox-client";

export default async function StudentNotificationsPage() {
  const { accessToken } = await requireStudent();
  const notifications = await listMyNotifications(accessToken);

  return (
    <PageContainer maxWidth="md">
      <StudentHeader title="Notifications" subtitle="Messages sent to you by ConceptDNA." />
      <NotificationsInboxClient accessToken={accessToken} initialNotifications={notifications} />
    </PageContainer>
  );
}
