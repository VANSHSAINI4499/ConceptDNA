// Mirrors app/milestones/schemas.py exactly.

export type MilestoneStatus = "locked" | "available" | "not_cleared" | "cleared";

export interface MilestoneProgressItem {
  sequence_order: number;
  name: string;
  status: MilestoneStatus;
  total_marks: number;
  pass_threshold: number;
  best_score: number | null;
  attempts: number;
  completed_at: string | null;
  best_attempt_test_id: string | null;
}

export interface MilestoneProgressResponse {
  items: MilestoneProgressItem[];
  current_sequence_order: number | null;
}

export interface MilestoneStartResponse {
  test_id: string;
}
