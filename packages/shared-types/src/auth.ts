export type Role = "student" | "admin";

export type ConsentStatus = "pending" | "verified" | "rejected";

export interface Profile {
  id: string;
  email: string;
  full_name: string;
  role: Role;
  date_of_birth: string;
  is_minor: boolean;
  created_at: string;
}

// Verification mechanism is intentionally undecided (see PRD.md) — a pending
// record only records that a minor's signup is gated, not how consent is proven.
export interface ConsentRecord {
  id: string;
  student_id: string;
  status: ConsentStatus;
  method: string | null;
  created_at: string;
  updated_at: string;
}
