import StudentHeader from "@/components/student/StudentHeader";
import PageContainer from "@/components/student/PageContainer";
import EmptyState from "@/components/EmptyState";
import { Card, CardTitle } from "@/components/Card";
import HelixProgress from "@/components/HelixProgress";
import { BrainIcon } from "@/components/Icons";
import { requireStudent } from "@/lib/require-student";
import { getLearningDna } from "@/lib/api";

export default async function LearningAnalysisPage() {
  const { accessToken } = await requireStudent();

  let learningDna;
  try {
    learningDna = await getLearningDna(accessToken);
  } catch {
    learningDna = null;
  }

  const hasData = learningDna?.has_data ?? false;

  return (
    <PageContainer>
      <StudentHeader title="Learning Analysis" subtitle="A deep-dive view of your Learning DNA, topic by topic." />

      {!hasData || !learningDna ? (
        <EmptyState
          icon={<BrainIcon size={22} />}
          title="Not enough attempts yet"
          description="Your Learning DNA fills in per topic as you complete tests — each subject gets its own breakdown here once there's data to show."
          actionLabel="Take a Test"
          actionHref="/student/tests/new"
        />
      ) : (
        <>
          <div className="mb-6 flex flex-wrap items-center gap-x-6 gap-y-2 rounded-lg border border-ink-60/15 bg-paper-card px-4 py-3 text-xs text-ink-60">
            <span className="flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full bg-[#3b82f6]" /> Accuracy strand
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full bg-[#8b5cf6]" /> Speed strand
            </span>
            <span>Strand thickness/opacity = how much data backs it, not how good you are</span>
          </div>

          <div className="space-y-6">
            {learningDna.subjects.map((s) => (
              <Card key={s.subject}>
                <CardTitle className="mb-4">{s.subject}</CardTitle>
                <div className="space-y-5">
                  {s.topics.map((t) => (
                    <HelixProgress
                      key={t.topic}
                      label={t.topic}
                      accuracyMastery={t.accuracy_mastery}
                      speedMastery={t.speed_mastery}
                      confidence={t.confidence}
                      questionsAttempted={t.questions_attempted}
                    />
                  ))}
                </div>
              </Card>
            ))}
          </div>
        </>
      )}
    </PageContainer>
  );
}
