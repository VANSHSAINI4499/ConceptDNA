// Mirrors app/system_health/schemas.py exactly.

export type HealthStatus = "operational" | "degraded" | "down" | "not_configured";

export interface HealthCheckItem {
  name: string;
  status: HealthStatus;
  detail: string;
}

export interface SystemHealthResponse {
  checks: HealthCheckItem[];
}
