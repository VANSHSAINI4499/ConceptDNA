// Mirrors app/admin/schemas.py's AI Question Studio section exactly.
import type { AcademicStandard } from "./ingestion";

export interface GenerateQuestionDraftRequest {
  standard: AcademicStandard;
  subject: string;
  chapter: string;
  difficulty: "easy" | "medium" | "hard";
  topic?: string | null;
}

export interface GeneratedOptionPreview {
  content: string;
  is_correct: boolean;
}

export interface GeneratedDraftPreview {
  stem_text: string;
  options: GeneratedOptionPreview[];
  explanation: string;
  difficulty: "easy" | "medium" | "hard";
  model: string;
}

export interface SaveQuestionDraftRequest {
  standard: AcademicStandard;
  subject: string;
  chapter: string;
  difficulty: "easy" | "medium" | "hard";
  topic?: string | null;
  stem_text: string;
  options: GeneratedOptionPreview[];
  explanation: string;
  generated_by_model?: string | null;
}
