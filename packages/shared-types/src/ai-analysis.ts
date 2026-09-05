// Mirrors app/ai_analysis/schemas.py exactly.

export type StudentAiAnalysisStatus = "completed" | "failed";

export interface GenerateAnalysisRequest {
  student_id: string;
  test_id?: string | null;
}

export interface StudentAiAnalysisListItem {
  id: string;
  student_id: string;
  student_name: string;
  test_id: string | null;
  status: StudentAiAnalysisStatus;
  summary: string | null;
  model_used: string | null;
  estimated_cost_usd: number | null;
  created_at: string;
}

export interface StudentAiAnalysisDetail extends StudentAiAnalysisListItem {
  strengths: string[] | null;
  weaknesses: string[] | null;
  recommended_actions: string[] | null;
  prompt_snapshot: string | null;
  raw_response_snapshot: string | null;
  input_tokens: number | null;
  output_tokens: number | null;
  response_time_ms: number | null;
  error_message: string | null;
  generated_by: string;
}
