import StudentHeader from "@/components/student/StudentHeader";
import PageContainer from "@/components/student/PageContainer";
import EmptyState from "@/components/EmptyState";
import { TargetIcon } from "@/components/Icons";
import { requireStudent } from "@/lib/require-student";
import { getRecoveryMissions } from "@/lib/api";
import RecoveryMissions from "./recovery-missions";

export default async function RecoveryPage() {
  const { accessToken } = await requireStudent();

  let missions;
  try {
    missions = await getRecoveryMissions(accessToken);
  } catch {
    missions = null;
  }

  const hasMissions = (missions?.missions.length ?? 0) > 0;

  return (
    <PageContainer maxWidth="lg">
      <StudentHeader
        title="Recovery Plan"
        subtitle="Targeted practice for the topics your Learning DNA shows as genuinely weak, not just untested."
      />

      {!missions || !hasMissions ? (
        <EmptyState
          icon={<TargetIcon size={22} />}
          title={missions?.has_data ? "Nothing needs recovery right now" : "Not enough attempts yet"}
          description={
            missions?.has_data
              ? "None of your topics with enough data are below the weak-topic threshold. Keep attempting new topics and this fills in if any need targeted practice."
              : "Recovery missions need enough attempts on a topic to trust the signal — not just one lucky or unlucky guess. This fills in as you complete more tests."
          }
          actionLabel="Take a Test"
          actionHref="/student/tests/new"
        />
      ) : (
        <RecoveryMissions accessToken={accessToken} missions={missions.missions} />
      )}
    </PageContainer>
  );
}
