// Mirrors app/announcements/schemas.py exactly.

export interface AnnouncementCreate {
  title: string;
  body: string;
  target_type: "all" | "batch" | "plan";
  target_batch_id?: string | null;
  target_plan_id?: string | null;
  starts_at: string;
  ends_at?: string | null;
}

export interface AnnouncementUpdate {
  title?: string;
  body?: string;
  starts_at?: string;
  ends_at?: string | null;
}

export interface AnnouncementResponse {
  id: string;
  title: string;
  body: string;
  target_type: string;
  target_batch_id: string | null;
  target_plan_id: string | null;
  starts_at: string;
  ends_at: string | null;
  status: "draft" | "scheduled" | "published" | "archived";
  created_at: string;
  updated_at: string;
}

export interface StudentAnnouncementItem {
  id: string;
  title: string;
  body: string;
  starts_at: string;
  ends_at: string | null;
}
