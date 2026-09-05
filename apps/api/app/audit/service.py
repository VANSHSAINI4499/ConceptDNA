import uuid

from sqlalchemy.orm import Session

from app.audit.models import AdminAuditLog


def log_admin_action(
    db: Session,
    actor_id: uuid.UUID,
    action: str,
    entity_type: str,
    entity_id: str | None = None,
    metadata: dict | None = None,
) -> AdminAuditLog:
    """Record one admin action. Deliberately just `db.add` — no commit here —
    so the audit row lands in the *same* transaction as the mutation it's
    logging (call this before the endpoint's own db.commit()). A mutation
    must never succeed with its audit entry silently lost, or vice versa.
    """
    row = AdminAuditLog(
        id=uuid.uuid4(),
        actor_id=actor_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=metadata,
    )
    db.add(row)
    return row
