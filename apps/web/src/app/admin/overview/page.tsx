import AdminStubPage from "@/components/admin/AdminStubPage";
import { BarChartIcon } from "@/components/Icons";

export default function PlatformAnalyticsPage() {
  return (
    <AdminStubPage
      title="Platform Analytics"
      subtitle="Cross-cohort trends — enrollment, engagement, and outcomes at a glance."
      icon={<BarChartIcon size={22} />}
      description="A platform-wide rollup distinct from per-test analytics isn't wired to a real aggregation endpoint yet."
      actionLabel="View Dashboard"
      actionHref="/admin"
    />
  );
}
