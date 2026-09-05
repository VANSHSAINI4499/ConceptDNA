// Mirrors app/recommendations/schemas.py exactly.
import type { RecoveryMission } from "./recovery";

export interface PinRecommendationRequest {
  subject: string;
  topic: string;
  note?: string | null;
}

export interface RecommendationPinResponse {
  id: string;
  student_id: string;
  subject: string;
  topic: string;
  note: string | null;
  is_active: boolean;
  pinned_by: string;
  pinned_by_name: string;
  created_at: string;
}

export interface StudentRecommendationsResponse {
  has_data: boolean;
  missions: RecoveryMission[];
  pins: RecommendationPinResponse[];
}
