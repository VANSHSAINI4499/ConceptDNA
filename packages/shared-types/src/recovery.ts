import type { Difficulty } from "./tests";

export interface RecoveryMission {
  subject: string;
  topic: string;
  accuracy_mastery: number;
  confidence: number;
  questions_attempted: number;
  questions_correct: number;
  reason: string;
  suggested_count: number;
  suggested_difficulty_mix: Partial<Record<Difficulty, number>>;
}

export interface RecoveryMissionsResponse {
  missions: RecoveryMission[];
  has_data: boolean;
}
