import AdminStubPage from "@/components/admin/AdminStubPage";
import { TicketIcon } from "@/components/Icons";

export default function SupportTicketsPage() {
  return (
    <AdminStubPage
      title="Support Tickets"
      subtitle="Student-reported issues and questions awaiting a reply."
      icon={<TicketIcon size={22} />}
      description="A support-ticket system isn't built yet."
    />
  );
}
