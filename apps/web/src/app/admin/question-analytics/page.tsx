import AdminStubPage from "@/components/admin/AdminStubPage";
import { BarChartIcon } from "@/components/Icons";

export default function QuestionAnalyticsPage() {
  return (
    <AdminStubPage
      title="Question Analytics"
      subtitle="Per-question accuracy and difficulty calibration across every test."
      icon={<BarChartIcon size={22} />}
      description="A cross-test question-level rollup isn't wired to a real endpoint yet — per-test accuracy is available today."
      actionLabel="View Test Analytics"
      actionHref="/admin/analytics"
    />
  );
}
