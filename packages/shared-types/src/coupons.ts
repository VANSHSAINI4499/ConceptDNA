// Mirrors app/coupons/schemas.py exactly.

export type CouponDiscountType = "percent" | "flat";

export interface CouponCreate {
  code: string;
  discount_type: CouponDiscountType;
  discount_value: number;
  valid_until?: string | null;
  usage_limit?: number | null;
  per_student_limit?: number;
  plan_code?: string | null;
}

export interface CouponUpdate {
  valid_until?: string | null;
  usage_limit?: number | null;
  per_student_limit?: number | null;
  is_active?: boolean | null;
}

export interface CouponResponse {
  id: string;
  code: string;
  discount_type: CouponDiscountType;
  discount_value: number;
  valid_from: string;
  valid_until: string | null;
  usage_limit: number | null;
  per_student_limit: number;
  plan_code: string | null;
  is_active: boolean;
  redemption_count: number;
  created_at: string;
  updated_at: string;
}

export interface CouponRedemptionItem {
  id: string;
  student_id: string;
  student_name: string;
  payment_id: string | null;
  redeemed_at: string;
}
