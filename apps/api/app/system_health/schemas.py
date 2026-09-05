from pydantic import BaseModel


class HealthCheckItem(BaseModel):
    name: str
    status: str  # "operational" | "degraded" | "down" | "not_configured"
    detail: str


class SystemHealthResponse(BaseModel):
    checks: list[HealthCheckItem]
