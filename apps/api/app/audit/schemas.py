from datetime import datetime

from pydantic import BaseModel


class AuditLogItem(BaseModel):
    id: str
    actor_id: str
    actor_name: str
    action: str
    entity_type: str
    entity_id: str | None
    details: dict | None
    created_at: datetime
