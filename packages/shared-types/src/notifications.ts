// Mirrors app/notifications/schemas.py exactly.

export interface NotificationTemplateCreate {
  name: string;
  trigger_event?: string | null;
  subject: string;
  body_html: string;
}

export interface NotificationTemplateUpdate {
  name?: string;
  trigger_event?: string | null;
  subject?: string;
  body_html?: string;
  is_active?: boolean;
}

export interface NotificationTemplateResponse {
  id: string;
  name: string;
  trigger_event: string | null;
  subject: string;
  body_html: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface SendNotificationRequest {
  target_type: "student" | "batch" | "all";
  target_id?: string | null;
  template_id?: string | null;
  subject?: string | null;
  body_html?: string | null;
}

export interface NotificationDeliveryItem {
  id: string;
  student_id: string;
  student_name: string;
  status: "sent" | "failed" | "read";
  error_message: string | null;
  sent_at: string;
  read_at: string | null;
}

export interface NotificationListItem {
  id: string;
  subject: string;
  target_type: string;
  target_id: string | null;
  target_label: string;
  sent_by_name: string;
  recipient_count: number;
  sent_count: number;
  failed_count: number;
  read_count: number;
  created_at: string;
}

export interface NotificationDetail extends NotificationListItem {
  body_html: string;
  deliveries: NotificationDeliveryItem[];
}

export interface StudentNotificationItem {
  id: string;
  subject: string;
  body_html: string;
  status: "sent" | "failed" | "read";
  sent_at: string;
  read_at: string | null;
}
