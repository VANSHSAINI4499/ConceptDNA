import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.announcements.models import Announcement
from app.announcements.schemas import (
    AnnouncementCreate,
    AnnouncementResponse,
    AnnouncementUpdate,
    StudentAnnouncementItem,
)
from app.announcements.service import (
    AnnouncementNotFoundError,
    archive_announcement,
    create_announcement,
    get_active_announcements_for_student,
    publish_due_scheduled_announcements,
    update_announcement,
)
from app.audit.service import log_admin_action
from app.auth.models import Profile
from app.core.db import get_db
from app.core.pagination import Page, PageParams
from app.core.security import require_admin, require_role

router = APIRouter(prefix="/admin/announcements", tags=["announcements"])
student_router = APIRouter(prefix="/announcements", tags=["announcements"])


def _response(a: Announcement) -> AnnouncementResponse:
    return AnnouncementResponse(
        id=str(a.id), title=a.title, body=a.body, target_type=a.target_type,
        target_batch_id=str(a.target_batch_id) if a.target_batch_id else None,
        target_plan_id=str(a.target_plan_id) if a.target_plan_id else None,
        starts_at=a.starts_at, ends_at=a.ends_at, status=a.status, created_at=a.created_at, updated_at=a.updated_at,
    )


@router.get("", response_model=Page[AnnouncementResponse])
def list_announcements(
    params: PageParams = Depends(), admin: Profile = Depends(require_admin), db: Session = Depends(get_db),
) -> Page[AnnouncementResponse]:
    publish_due_scheduled_announcements(db)
    query = db.query(Announcement)
    total = query.count()
    rows = query.order_by(Announcement.created_at.desc()).offset(params.offset).limit(params.page_size).all()
    return Page(items=[_response(a) for a in rows], total=total, page=params.page, page_size=params.page_size)


@router.post("", response_model=AnnouncementResponse, status_code=201)
def create_announcement_endpoint(
    body: AnnouncementCreate, admin: Profile = Depends(require_admin), db: Session = Depends(get_db),
) -> AnnouncementResponse:
    announcement = create_announcement(
        db, admin.id, title=body.title, body=body.body, target_type=body.target_type,
        target_batch_id=uuid.UUID(body.target_batch_id) if body.target_batch_id else None,
        target_plan_id=uuid.UUID(body.target_plan_id) if body.target_plan_id else None,
        starts_at=body.starts_at, ends_at=body.ends_at,
    )
    log_admin_action(db, admin.id, "announcement.create", "announcement", str(announcement.id))
    db.commit()
    return _response(announcement)


@router.patch("/{announcement_id}", response_model=AnnouncementResponse)
def update_announcement_endpoint(
    announcement_id: uuid.UUID, body: AnnouncementUpdate,
    admin: Profile = Depends(require_admin), db: Session = Depends(get_db),
) -> AnnouncementResponse:
    try:
        announcement = update_announcement(
            db, announcement_id, title=body.title, body=body.body, starts_at=body.starts_at, ends_at=body.ends_at,
        )
    except AnnouncementNotFoundError as exc:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": str(exc)}) from exc
    log_admin_action(db, admin.id, "announcement.update", "announcement", str(announcement.id))
    db.commit()
    return _response(announcement)


@router.post("/{announcement_id}/archive", response_model=AnnouncementResponse)
def archive_announcement_endpoint(
    announcement_id: uuid.UUID, admin: Profile = Depends(require_admin), db: Session = Depends(get_db),
) -> AnnouncementResponse:
    """Soft-disable only (Rules.md) — never deleted."""
    try:
        announcement = archive_announcement(db, announcement_id)
    except AnnouncementNotFoundError as exc:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": str(exc)}) from exc
    log_admin_action(db, admin.id, "announcement.archive", "announcement", str(announcement.id))
    db.commit()
    return _response(announcement)


# --- Student-facing: only announcements real, live, and targeted at THIS student ---


@student_router.get("/active", response_model=list[StudentAnnouncementItem])
def get_my_active_announcements(
    student: Profile = Depends(require_role("student")), db: Session = Depends(get_db),
) -> list[StudentAnnouncementItem]:
    publish_due_scheduled_announcements(db)
    rows = get_active_announcements_for_student(db, student)
    return [
        StudentAnnouncementItem(id=str(a.id), title=a.title, body=a.body, starts_at=a.starts_at, ends_at=a.ends_at)
        for a in rows
    ]
