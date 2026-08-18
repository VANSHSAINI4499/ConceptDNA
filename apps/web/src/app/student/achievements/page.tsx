import StudentHeader from "@/components/student/StudentHeader";
import PageContainer from "@/components/student/PageContainer";
import EmptyState from "@/components/EmptyState";
import { TrophyIcon } from "@/components/Icons";

export default function AchievementsPage() {
  return (
    <PageContainer>
      <StudentHeader title="Achievements" subtitle="Milestones earned across your NEET preparation." />
      <EmptyState
        icon={<TrophyIcon size={22} />}
        title="No achievements unlocked yet"
        description="Complete your first Diagnostic Test to start earning milestones — streaks, accuracy thresholds, and syllabus coverage."
        actionLabel="Take Diagnostic Test"
        actionHref="/student/tests/new"
      />
    </PageContainer>
  );
}
