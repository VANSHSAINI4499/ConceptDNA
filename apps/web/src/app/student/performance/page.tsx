import type { AirPredictionResponse } from "@conceptdna/shared-types";
import { requireStudent } from "@/lib/require-student";
import { getStudentAnalytics, getAirPrediction } from "@/shared/services";
import { AnalyticsProvider } from "@/features/student/analytics/context/AnalyticsContext";
import { PerformanceView } from "@/features/student/analytics/components/PerformanceView";

export default async function PerformancePage() {
  const { profile, accessToken } = await requireStudent();

  let airPrediction: AirPredictionResponse | null = null;
  try {
    airPrediction = await getAirPrediction(accessToken);
  } catch {
    airPrediction = null;
  }

  let analytics;
  try {
    analytics = await getStudentAnalytics(accessToken);
  } catch {
    analytics = {
      overall: {
        tests_completed: 0,
        questions_attempted: 0,
        questions_correct: 0,
        accuracy_percentage: null,
        average_score: null,
        average_time_per_question_seconds: null,
      },
      subjects: [
        { subject: "Physics", questions_attempted: 0, questions_correct: 0, accuracy_percentage: null, average_time_seconds: null },
        { subject: "Chemistry", questions_attempted: 0, questions_correct: 0, accuracy_percentage: null, average_time_seconds: null },
        { subject: "Botany", questions_attempted: 0, questions_correct: 0, accuracy_percentage: null, average_time_seconds: null },
        { subject: "Zoology", questions_attempted: 0, questions_correct: 0, accuracy_percentage: null, average_time_seconds: null },
      ],
      difficulties: [
        { difficulty: "easy", questions_attempted: 0, questions_correct: 0, accuracy_percentage: null },
        { difficulty: "medium", questions_attempted: 0, questions_correct: 0, accuracy_percentage: null },
        { difficulty: "hard", questions_attempted: 0, questions_correct: 0, accuracy_percentage: null },
      ],
      topics: [],
      progression: [],
    };
  }

  return (
    <AnalyticsProvider analytics={analytics}>
      <PerformanceView profile={profile} analytics={analytics} airPrediction={airPrediction} />
    </AnalyticsProvider>
  );
}
