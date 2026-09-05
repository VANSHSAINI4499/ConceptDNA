// Mirrors app/test_templates/schemas.py exactly.
import type { AcademicStandard } from "./ingestion";

export interface TestTemplateConfig {
  question_count: number;
  difficulty_mix?: Record<string, number> | null;
  marking_scheme: { correct: number; wrong: number; unattempted: number };
  duration_minutes: number;
}

export interface TestTemplateCreate {
  name: string;
  test_type: "diagnostic" | "practice" | "mock";
  standard: AcademicStandard;
  config: TestTemplateConfig;
}

export interface TestTemplateUpdate {
  name?: string;
  config?: TestTemplateConfig;
  available_from?: string | null;
  available_until?: string | null;
}

export interface TestTemplateResponse {
  id: string;
  name: string;
  test_type: "diagnostic" | "practice" | "mock";
  standard: AcademicStandard;
  config: TestTemplateConfig;
  status: "draft" | "published" | "archived";
  available_from: string | null;
  available_until: string | null;
  question_count: number;
  created_by: string;
  created_at: string;
  updated_at: string;
}

export interface AssignTemplateRequest {
  batch_id?: string | null;
  student_ids?: string[] | null;
}

export interface AssignTemplateResponse {
  assigned_count: number;
  already_assigned_count: number;
  skipped_wrong_standard_count: number;
}

export interface TemplateAssignmentItem {
  id: string;
  batch_id: string | null;
  batch_name: string | null;
  student_id: string | null;
  student_name: string | null;
  student_count: number;
  assigned_at: string;
}

export interface LiveAttemptItem {
  attempt_id: string;
  student_id: string;
  student_name: string;
  template_id: string;
  template_name: string;
  started_at: string;
  remaining_seconds: number | null;
}

export interface TemplateAnalyticsItem {
  template_id: string;
  template_name: string;
  attempt_count: number;
  submitted_count: number;
  average_score: number | null;
  top_scores: { student_name: string; score: number }[];
  chapter_accuracy: Record<string, number>;
}
