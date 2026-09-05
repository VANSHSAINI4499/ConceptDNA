// Mirrors app/billing/schemas.py exactly.

export type PlanStatus = "none" | "pending" | "active" | "expired";
export type PaymentStatus = "pending" | "successful" | "failed";

export interface PlanResponse {
  code: string;
  name: string;
  price_inr: number;
  validity_days: number;
  features: string[];
}

export interface CreateOrderRequest {
  plan_code: string;
  coupon_code?: string | null;
}

export interface CreateOrderResponse {
  payment_id: string;
  gateway_order_id: string;
  amount_inr: number;
  currency: string;
  key_id: string;
  plan: PlanResponse;
}

export interface PaymentResponse {
  id: string;
  plan: PlanResponse;
  status: PaymentStatus;
  amount_inr: number;
  confirmation_email_sent_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface BillingStatusResponse {
  plan_status: PlanStatus;
  plan: PlanResponse | null;
  plan_started_at: string | null;
  plan_expires_at: string | null;
}

// --- Admin: Payments (Phase 9) ---

export interface AdminPaymentResponse extends PaymentResponse {
  student_id: string;
  student_name: string;
  student_email: string;
  coupon_code: string | null;
  refunded_at: string | null;
  refund_reason: string | null;
}

export interface RefundPaymentRequest {
  reason: string;
}
