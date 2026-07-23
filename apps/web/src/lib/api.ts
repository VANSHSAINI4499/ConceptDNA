const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export class ApiError extends Error {}

async function parseError(res: Response): Promise<never> {
  const body = await res.json().catch(() => null);
  throw new ApiError(body?.message ?? "Something went wrong. Please try again.");
}

export interface ProfileResponse {
  id: string;
  email: string;
  full_name: string;
  role: "student" | "admin";
  date_of_birth: string;
  is_minor: boolean;
  created_at: string;
  consent_status: "pending" | "verified" | "rejected" | null;
}

// Idempotent: safe to call again on an existing profile (e.g. a returning
// user whose email confirmation happened out-of-band).
export async function completeSignup(
  accessToken: string,
  payload: { full_name: string; date_of_birth: string },
): Promise<ProfileResponse> {
  const res = await fetch(`${API_BASE_URL}/auth/complete-signup`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify(payload),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function getMe(accessToken: string): Promise<ProfileResponse> {
  const res = await fetch(`${API_BASE_URL}/auth/me`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

// Returns null instead of throwing on a 404 — the one expected case being a
// Student whose email confirmation happened after signup (see signup/page.tsx).
export async function getMeOrNull(accessToken: string): Promise<ProfileResponse | null> {
  const res = await fetch(`${API_BASE_URL}/auth/me`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (res.status === 404) return null;
  if (!res.ok) return parseError(res);
  return res.json();
}
