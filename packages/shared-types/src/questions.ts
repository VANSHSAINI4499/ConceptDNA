// Polymorphic question schema — see Architecture.md "Question / option schema".
export type QuestionType =
  | "single_correct"
  | "assertion_reason"
  | "statement_pair"
  | "match_following"
  | "multi_statement_count"
  | "multi_part_numerical"
  | "image_dependent";

export type OptionType = "text" | "image" | "latex";

// Never auto-published — see Rules.md. approved is the only status a Student may see.
export type QuestionStatus = "pending_review" | "approved" | "rejected";

export interface QuestionOption {
  id: string;
  question_id: string;
  option_type: OptionType;
  content: string;
  is_correct: boolean;
  order_index: number;
  label: string | null;
}

export interface Question {
  id: string;
  question_type: QuestionType;
  subject: string | null;
  chapter: string | null;
  topic: string | null;
  difficulty: string | null;
  estimated_time_seconds: number | null;
  stem_text: string | null;
  // Source page-image crop — always persisted, per Architecture.md.
  source_page_image_url: string;
  confidence_score: number | null;
  status: QuestionStatus;
  bloom_taxonomy: string | null;
  ncert_mapping: string | null;
  // Type-specific structured data (e.g. match_following pairs, assertion/reason parts).
  metadata: Record<string, unknown> | null;
  options: QuestionOption[];
  created_at: string;
  updated_at: string;
}
