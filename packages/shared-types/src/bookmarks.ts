// Mirrors app/bookmarks/schemas.py exactly.

export interface BookmarkToggleRequest {
  question_id: string;
  source_test_id?: string | null;
}

export interface BookmarkToggleResponse {
  // True if this call created the bookmark, False if it removed an
  // existing one.
  bookmarked: boolean;
  question_id: string;
}

export interface BookmarkItem {
  id: string;
  question_id: string;
  source_test_id: string | null;
  created_at: string;
  // Denormalized read-only from the joined Question row — never a
  // separate copy of question data, always current.
  subject: string | null;
  chapter: string | null;
  topic: string | null;
  difficulty: string | null;
  question_type: string;
  stem_text: string | null;
}

export interface BookmarkListResponse {
  items: BookmarkItem[];
  total: number;
}
