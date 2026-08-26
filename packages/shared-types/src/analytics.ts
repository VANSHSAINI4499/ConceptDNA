export interface OverallStats {
  tests_completed: number;
  questions_attempted: number;
  questions_correct: number;
  accuracy_percentage: number | null;
  average_score: number | null;
  average_time_per_question_seconds: number | null;
}

export interface SubjectPerformance {
  subject: string;
  questions_attempted: number;
  questions_correct: number;
  accuracy_percentage: number | null;
  average_time_seconds: number | null;
}

export interface DifficultyPerformance {
  difficulty: "easy" | "medium" | "hard" | string;
  questions_attempted: number;
  questions_correct: number;
  accuracy_percentage: number | null;
}

export interface TopicPerformance {
  subject: string;
  chapter: string | null;
  topic: string | null;
  questions_attempted: number;
  questions_correct: number;
  accuracy_percentage: number | null;
}

export interface TestProgressionItem {
  test_id: string;
  attempt_id: string;
  test_type: string;
  submitted_at: string;
  score: number;
  max_possible_score: number;
  accuracy_percentage: number | null;
  time_spent_seconds: number;
  // The practice subject chosen for this test; null for diagnostic/mock
  // (spans all subjects) — same "All Subjects" convention Test History uses.
  subject: string | null;
  // Total questions in the test — enables a real average-time-per-question
  // calculation without reverse-engineering it from max_possible_score.
  question_count: number;
}

export interface StudentAnalyticsResponse {
  overall: OverallStats;
  subjects: SubjectPerformance[];
  difficulties: DifficultyPerformance[];
  topics: TopicPerformance[];
  progression: TestProgressionItem[];
}

export interface TopicMasteryItem {
  topic: string;
  accuracy_mastery: number;
  speed_mastery: number;
  confidence: number;
  questions_attempted: number;
  questions_correct: number;
}

export interface SubjectMastery {
  subject: string;
  topics: TopicMasteryItem[];
}

export interface LearningDnaResponse {
  subjects: SubjectMastery[];
  has_data: boolean;
}

export interface AirPredictionResponse {
  has_data: boolean;
  predicted_marks_low: number | null;
  predicted_marks_high: number | null;
  predicted_rank_low: number | null;
  predicted_rank_high: number | null;
  percentile_estimate: number | null;
  confidence_basis: string | null;
  methodology_note: string | null;
}
