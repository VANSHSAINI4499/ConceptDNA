import AdminStubPage from "@/components/admin/AdminStubPage";
import { LayersIcon } from "@/components/Icons";

export default function BatchesPage() {
  return (
    <AdminStubPage
      title="Batches"
      subtitle="Group students into cohorts and track batch-level performance."
      icon={<LayersIcon size={22} />}
      description="Batch/cohort grouping isn't wired to a real data model yet — students exist individually today."
      actionLabel="View Students"
      actionHref="/admin/students"
    />
  );
}
