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
// "extracted"/"draft" are AI Question Studio's pre-review states (Phase 5)
// — "approved" stays the one and only student-eligibility gate everywhere
// it's already checked; these are additive, not a replacement for it.
export type QuestionStatus = "draft" | "extracted" | "pending_review" | "approved" | "rejected";

// Which crop-provider produced source_page_image_url/image_url — "embedded"
// (extracted from the PDF's own embedded images), "yolo" (reserved for a
// future detection-based fallback, not built yet), or "full_page" (no
// confident per-question crop found, per app/ai_pipeline/crop_provider.py).
export type CropSource = "embedded" | "yolo" | "full_page" | "manual";

export interface QuestionOption {
  id: string;
  question_id: string;
  option_type: OptionType;
  content: string;
  // A real, admin-cropped asset — see POST .../crop-image. Null until an
  // admin explicitly crops one; never set by extraction.
  image_url: string | null;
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
  extraction_confidence: number | null;
  classification_confidence: number | null;
  validation_confidence: number | null;
  status: QuestionStatus;
  bloom_taxonomy: string | null;
  ncert_mapping: string | null;
  // Type-specific structured data (e.g. match_following pairs, assertion/reason parts).
  metadata: Record<string, unknown> | null;
  options: QuestionOption[];
  created_at: string;
  updated_at: string;
  // --- Provenance (Phase 2) ---
  upload_id: string | null;
  source_page_number: number | null;
  source_question_number: number | null;
  extraction_model: string | null;
}

// --- Admin Review UI (Phase 3, brought forward) response/request shapes ---
// These mirror app/admin/schemas.py exactly — they're API DTOs, not the raw
// domain model above (e.g. classification_model/needs_priority_review are
// derived from Question.metadata server-side, not stored fields).

export interface QuestionListItem {
  id: string;
  upload_id: string | null;
  source_page_number: number | null;
  source_question_number: number | null;
  // Printed number on the source paper — the pdf_ingest pipeline's
  // deterministic anchor. Null for old vision-pipeline rows.
  question_number: number | null;
  question_type: QuestionType;
  subject: string | null;
  chapter: string | null;
  topic: string | null;
  difficulty: string | null;
  status: QuestionStatus;
  confidence_score: number | null;
  extraction_confidence: number | null;
  classification_confidence: number | null;
  validation_confidence: number | null;
  answer_key_confidence: number | null;
  needs_priority_review: boolean;
  extraction_model: string | null;
  classification_model: string | null;
  crop_source: CropSource | null;
  integrity_review_status: IntegrityReviewStatus | null;
  integrity_review_severity: string | null;
  verification_status: string;
  verification_confidence: number | null;
  is_retired: boolean;
  tags: string[];
  created_at: string;
}

export interface ValidationNotes {
  is_complete: boolean;
  all_options_present: boolean;
  missing_text_detected: boolean;
  numbering_correct: boolean;
  text_matches_image: boolean;
  question_notes: string;
  subject_correct: boolean;
  chapter_correct: boolean;
  topic_correct: boolean;
  difficulty_reasonable: boolean;
  estimated_time_reasonable: boolean;
  classification_notes: string;
  references_figure: boolean;
  figure_attached: boolean;
  crop_contains_correct_figure: boolean;
  diagram_notes: string;
}

export interface AnswerKeyNotes {
  correct_option_order_index: number;
  is_ambiguous: boolean;
  explanation: string;
  reasoning: string;
}

// --- Answer-key integrity review (remediation for the read-only audit at
// apps/api/scripts/question_bank_integrity_audit.py) — mirrors
// app/admin/schemas.py's IntegrityReviewInfo exactly. The audit only flags
// disagreement between the stored answer key and the AI explanation; it
// never decides which side is correct. Resolving a flag is always an
// explicit Admin decision recorded here, never an automated rewrite.
export type IntegrityReviewStatus = "flagged" | "resolved";
export type IntegrityReviewResolution = "kept_stored" | "corrected" | "escalated";

export interface IntegrityReviewInfo {
  status: IntegrityReviewStatus;
  resolution: IntegrityReviewResolution | null;
  resolution_notes: string | null;
  severity: "CRITICAL" | "MEDIUM" | "LOW";
  confidence: number | null;
  stored_correct_option_id: string;
  stored_correct_option_text: string;
  explanation_detected_option_id: string | null;
  explanation_detected_option_text: string | null;
  reason: string | null;
  source_paper: string | null;
  issue_codes: string[];
  flagged_at: string;
  resolved_at: string | null;
  resolved_by_id: string | null;
  resolved_by_email: string | null;
}

export interface IntegrityReviewResolveRequest {
  resolution: IntegrityReviewResolution;
  notes?: string | null;
}

export interface QuestionDetailResponse {
  id: string;
  upload_id: string | null;
  source_page_number: number | null;
  source_question_number: number | null;
  question_number: number | null;
  question_type: QuestionType;
  stem_text: string | null;
  // Structured-question-content initiative, Phase 4. Distinct from
  // `structured_data` below (the OLD Gemini-vision extraction path's raw
  // per-question blob) — this is the NEW canonical column populated for
  // pdf_ingest/local_extraction-sourced questions.
  structured_content: Record<string, unknown> | null;
  // stem_text up to (not including) the content structured_content
  // already covers — presentation-only (the editor's editable "Question
  // text" textarea keeps binding to the real, full stem_text).
  intro_text: string | null;
  options: QuestionOption[];
  subject: string | null;
  chapter: string | null;
  topic: string | null;
  difficulty: string | null;
  estimated_time_seconds: number | null;
  status: QuestionStatus;
  confidence_score: number | null;
  extraction_confidence: number | null;
  classification_confidence: number | null;
  validation_confidence: number | null;
  answer_key_confidence: number | null;
  needs_priority_review: boolean;
  confidence_reasons: string[];
  has_figure: boolean;
  structured_data: Record<string, unknown>;
  uncertainty_notes: string;
  extraction_model: string | null;
  classification_model: string | null;
  classification_uncertainty_notes: string | null;
  crop_source: CropSource | null;
  image_url: string;
  // Rendered SOLUTION-PDF page for a pdf_ingest question's worked solution;
  // shown in the editor as the reference for a manual explanation fix.
  solution_image_url: string | null;
  // Auto-detected question figure (what students see); null when none.
  figure_image_url?: string | null;
  validation_model: string | null;
  validation_notes: ValidationNotes | null;
  answer_key_model: string | null;
  answer_key_notes: AnswerKeyNotes | null;
  integrity_review: IntegrityReviewInfo | null;
  verification_status: string;
  verification_confidence: number | null;
  verification_version: string | null;
  verified_at: string | null;
  is_retired: boolean;
  tags: string[];
  metadata: Record<string, unknown> | null;
  created_at: string;
  updated_at: string;
}

export interface CropOptionImageRequest {
  x: number;
  y: number;
  width: number;
  height: number;
}

export interface OptionUpdate {
  option_type: OptionType;
  content: string;
  is_correct: boolean;
  order_index: number;
  label: string | null;
}

export interface QuestionUpdate {
  stem_text?: string;
  subject?: string;
  chapter?: string;
  topic?: string;
  difficulty?: string;
  estimated_time_seconds?: number;
  options?: OptionUpdate[];
  explanation?: string;
}

export interface QuestionRejectRequest {
  reason?: string | null;
}

export interface PaginatedQuestions {
  items: QuestionListItem[];
  total: number;
  page: number;
  page_size: number;
}

// Keep in sync with QUESTION_SORT_COLUMNS in app/admin/router.py.
export type QuestionSortField =
  | "confidence"
  | "created_at"
  | "updated_at"
  | "difficulty"
  | "subject"
  | "question_number";

export interface QuestionListFilters {
  upload_id?: string;
  standard?: string;
  subject?: string;
  chapter?: string;
  topic?: string;
  difficulty?: string;
  status?: string;
  search?: string;
  tag?: string;
  include_retired?: boolean;
  integrity_status?: string;
  sort_by?: QuestionSortField;
  sort_dir?: "asc" | "desc";
  page?: number;
  page_size?: number;
}

// --- Question Bank / Question Analytics (Phase 6) ---

export interface QuestionUsageResponse {
  test_count: number;
  attempt_answer_count: number;
}

export interface QuestionAnalyticsItem {
  id: string;
  stem_text: string | null;
  subject: string | null;
  chapter: string | null;
  difficulty: string | null;
  times_served: number;
  accuracy: number | null;
  average_time_seconds: number | null;
  discrimination: number | null;
}

export interface ChapterCoverageItem {
  chapter_id: string;
  chapter_name: string;
  subject_name: string | null;
  approved_question_count: number;
  is_gap: boolean;
}
