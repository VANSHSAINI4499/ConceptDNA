// Mirrors app/content/schemas.py exactly.

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

import type { AcademicStandard } from "./ingestion";

export type StudyMaterialType = "pdf" | "video" | "note";

export interface SubjectResponse {
  id: string;
  name: string;
  standard: AcademicStandard;
  code: string;
  order_index: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface SubjectCreate {
  name: string;
  standard: AcademicStandard;
  code: string;
  order_index?: number;
}

export interface SubjectUpdate {
  name?: string;
  code?: string;
  order_index?: number;
  is_active?: boolean;
}

export interface ChapterResponse {
  id: string;
  subject_id: string;
  name: string;
  order_index: number;
  weightage: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface ChapterCreate {
  subject_id: string;
  name: string;
  order_index?: number;
  weightage?: number;
}

export interface ChapterUpdate {
  name?: string;
  order_index?: number;
  weightage?: number;
  is_active?: boolean;
}

export interface StudyMaterialResponse {
  id: string;
  subject_id: string;
  chapter_id: string | null;
  title: string;
  material_type: StudyMaterialType;
  storage_key: string | null;
  external_url: string | null;
  is_published: boolean;
  uploaded_by: string;
  created_at: string;
  updated_at: string;
}

export interface StudyMaterialUpdate {
  title?: string;
  chapter_id?: string | null;
  external_url?: string;
  is_published?: boolean;
}
