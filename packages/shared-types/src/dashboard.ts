// Mirrors app/dashboard/schemas.py exactly.

export interface WeakestTopicItem {
  subject: string;
  topic: string;
  average_accuracy_mastery: number;
  student_count: number;
}

export interface DashboardSummary {
  active_students: number;
  new_enrollments_7d: number;
  total_batches: number;
  active_batches: number;
  weakest_topics: WeakestTopicItem[];
}

export interface DailyCount {
  date: string;
  count: number;
}

export interface PlatformSubjectPerformance {
  subject: string;
  accuracy: number;
  attempt_answer_count: number;
}

export interface PlatformFunnel {
  signups: number;
  enrolled: number;
  took_first_test: number;
  repeat_test_taker: number;
}

export interface PlatformAnalytics {
  signups_by_day: DailyCount[];
  submitted_attempts_by_day: DailyCount[];
  total_attempts: number;
  average_score: number | null;
  subject_performance: PlatformSubjectPerformance[];
  funnel: PlatformFunnel;
}
