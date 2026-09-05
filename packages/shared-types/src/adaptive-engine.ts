// Mirrors app/adaptive_engine/schemas.py exactly.

export interface AdaptiveEngineValues {
  recent_attempts_window: number;
  min_attempts_for_adaptive_subject: number;
  min_attempts_for_topic_confidence: number;
  adaptive_pool_weights: { weak: number; recent_mistakes: number; exploration: number; maintenance: number };
  baseline_pool_weights: { exploration: number; coverage: number; light_targeting: number };
  weakness_score_weights: {
    accuracy: number;
    recent_mistakes: number;
    difficulty_failure: number;
    time_inefficiency: number;
    regression: number;
  };
  max_weak_topics_per_set: number;
  max_recent_mistake_topics: number;
  max_exploration_topics: number;
  max_maintenance_topics: number;
}

export interface AdaptiveEngineConfigCreate {
  values: AdaptiveEngineValues;
  notes?: string | null;
}

export interface AdaptiveEngineConfigResponse {
  id: string;
  version: number;
  values: AdaptiveEngineValues;
  notes: string | null;
  is_active: boolean;
  created_by: string;
  created_at: string;
}

export interface SimulateRequest {
  student_id: string;
  subject: string;
  count?: number;
  chapter?: string | null;
  values?: AdaptiveEngineValues | null;
}

export interface SimulatePoolSlice {
  pool: string;
  topic: string | null;
  count: number;
}

export interface SimulateResponse {
  strategy: string;
  pools: SimulatePoolSlice[];
  question_count: number;
}
