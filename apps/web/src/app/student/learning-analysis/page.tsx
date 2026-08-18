import StudentHeader from "@/components/student/StudentHeader";
import PageContainer from "@/components/student/PageContainer";
import EmptyState from "@/components/EmptyState";
import { BrainIcon } from "@/components/Icons";

export default function LearningAnalysisPage() {
  return (
    <PageContainer>
      <StudentHeader title="Learning Analysis" subtitle="A deep-dive view of your Learning DNA, topic by topic." />
      <EmptyState
        icon={<BrainIcon size={22} />}
        title="Deep Learning DNA analysis not live yet"
        description="This expands on the Learning DNA radar on your dashboard with a full topic-by-topic breakdown, once the underlying analysis engine ships."
        actionLabel="View Dashboard"
        actionHref="/student"
      />
    </PageContainer>
  );
}
