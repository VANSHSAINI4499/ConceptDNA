// Mirrors app/support_tickets/schemas.py exactly.

export interface CreateTicketRequest {
  subject: string;
  body: string;
  priority?: string;
}

export interface ReplyRequest {
  body: string;
}

export interface UpdateTicketRequest {
  status?: string;
  priority?: string;
  assigned_to?: string;
}

export interface TicketMessageItem {
  id: string;
  sender_id: string;
  sender_name: string;
  sender_role: "student" | "admin";
  body: string;
  created_at: string;
}

export interface TicketListItem {
  id: string;
  student_id: string;
  student_name: string;
  subject: string;
  status: "open" | "in_progress" | "resolved" | "closed";
  priority: "low" | "medium" | "high" | "urgent";
  assigned_to: string | null;
  assigned_to_name: string | null;
  sla_due_at: string;
  resolved_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface TicketDetail extends TicketListItem {
  messages: TicketMessageItem[];
}
