// Mirrors app/platform_settings/schemas.py exactly.

export interface SecretStatusItem {
  name: string;
  configured: boolean;
}

export interface PlatformSettingsUpdate {
  platform_name?: string;
  support_email?: string;
  support_phone?: string | null;
  maintenance_mode?: boolean;
  default_test_seconds_per_question?: number;
  ai_model_choice?: string | null;
}

export interface PlatformSettingsResponse {
  platform_name: string;
  support_email: string;
  support_phone: string | null;
  maintenance_mode: boolean;
  default_test_seconds_per_question: number | null;
  ai_model_choice: string | null;
  updated_at: string;
  updated_by_name: string | null;
  secrets: SecretStatusItem[];
}

export interface PublicSettingsResponse {
  platform_name: string;
  support_email: string;
  support_phone: string | null;
  maintenance_mode: boolean;
}
