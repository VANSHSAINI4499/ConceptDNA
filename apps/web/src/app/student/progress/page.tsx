import StudentHeader from "@/components/student/StudentHeader";
import PageContainer from "@/components/student/PageContainer";
import EmptyState from "@/components/EmptyState";
import { TrendingUpIcon } from "@/components/Icons";

export default function ProgressPage() {
  return (
    <PageContainer>
      <StudentHeader title="Progress" subtitle="Your preparation trend over time, test by test." />
      <EmptyState
        icon={<TrendingUpIcon size={24} />}
        title="Not enough attempts yet to chart a trend"
        description="Progress tracking needs at least a few completed tests to show a meaningful trend line. Your Performance page already has what's available today."
        actionLabel="View Performance"
        actionHref="/student/performance"
      />
    </PageContainer>
  );
}
