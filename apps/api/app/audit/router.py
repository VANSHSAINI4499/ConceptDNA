import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.audit.models import AdminAuditLog
from app.audit.schemas import AuditLogItem
from app.auth.models import Profile
from app.core.db import get_db
from app.core.pagination import Page, PageParams
from app.core.security import require_admin

router = APIRouter(prefix="/admin/audit-logs", tags=["audit-logs"])


def _item(log: AdminAuditLog, actor_name: str) -> AuditLogItem:
    return AuditLogItem(
        id=str(log.id), actor_id=str(log.actor_id), actor_name=actor_name, action=log.action,
        entity_type=log.entity_type, entity_id=log.entity_id, details=log.details, created_at=log.created_at,
    )


@router.get("", response_model=Page[AuditLogItem])
def list_audit_logs(
    actor_id: uuid.UUID | None = Query(default=None),
    action: str | None = Query(default=None),
    entity_type: str | None = Query(default=None),
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    params: PageParams = Depends(),
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Page[AuditLogItem]:
    """The real read UI over the Phase 2 audit ledger — every mutating
    admin action from Phases 3-11 writes here via log_admin_action, in the
    same transaction as the mutation it logs."""
    query = db.query(AdminAuditLog)
    if actor_id is not None:
        query = query.filter(AdminAuditLog.actor_id == actor_id)
    if action is not None:
        query = query.filter(AdminAuditLog.action == action)
    if entity_type is not None:
        query = query.filter(AdminAuditLog.entity_type == entity_type)
    if date_from is not None:
        query = query.filter(AdminAuditLog.created_at >= date_from)
    if date_to is not None:
        query = query.filter(AdminAuditLog.created_at <= date_to)

    total = query.count()
    rows = query.order_by(AdminAuditLog.created_at.desc()).offset(params.offset).limit(params.page_size).all()

    actor_name_by_id = (
        {p.id: p.full_name for p in db.query(Profile).filter(Profile.id.in_([r.actor_id for r in rows])).all()}
        if rows else {}
    )
    return Page(
        items=[_item(r, actor_name_by_id.get(r.actor_id, "Unknown")) for r in rows],
        total=total, page=params.page, page_size=params.page_size,
    )


@router.get("/{log_id}", response_model=AuditLogItem)
def get_audit_log(log_id: uuid.UUID, admin: Profile = Depends(require_admin), db: Session = Depends(get_db)) -> AuditLogItem:
    log = db.get(AdminAuditLog, log_id)
    if log is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such audit log entry."})
    actor = db.get(Profile, log.actor_id)
    return _item(log, actor.full_name if actor else "Unknown")
