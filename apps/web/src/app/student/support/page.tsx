import PageContainer from "@/components/student/PageContainer";
import StudentHeader from "@/components/student/StudentHeader";
import { requireStudent } from "@/lib/require-student";
import { listMyTickets } from "@/lib/api";
import SupportClient from "./support-client";

export default async function StudentSupportPage() {
  const { accessToken } = await requireStudent();
  const tickets = await listMyTickets(accessToken);

  return (
    <PageContainer maxWidth="lg">
      <StudentHeader title="Support" subtitle="Raise an issue and hear back from the ConceptDNA team." />
      <SupportClient accessToken={accessToken} initialTickets={tickets} />
    </PageContainer>
  );
}
