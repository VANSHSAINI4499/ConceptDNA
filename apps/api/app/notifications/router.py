import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.audit.service import log_admin_action
from app.auth.models import Profile
from app.core.db import get_db
from app.core.pagination import Page, PageParams
from app.core.security import require_admin, require_role
from app.notifications.models import Notification, NotificationDelivery, NotificationTemplate
from app.notifications.schemas import (
    NotificationDeliveryItem,
    NotificationDetail,
    NotificationListItem,
    NotificationTemplateCreate,
    NotificationTemplateResponse,
    NotificationTemplateUpdate,
    SendNotificationRequest,
    StudentNotificationItem,
)
from app.notifications.service import TargetNotFoundError, TemplateNotFoundError, mark_delivery_read, send_notification
from app.students.models import Batch

router = APIRouter(prefix="/admin/notifications", tags=["notifications"])
student_router = APIRouter(prefix="/notifications", tags=["notifications"])


def _template_response(t: NotificationTemplate) -> NotificationTemplateResponse:
    return NotificationTemplateResponse(
        id=str(t.id), name=t.name, trigger_event=t.trigger_event, subject=t.subject, body_html=t.body_html,
        is_active=t.is_active, created_at=t.created_at, updated_at=t.updated_at,
    )


@router.get("/templates", response_model=list[NotificationTemplateResponse])
def list_templates(admin: Profile = Depends(require_admin), db: Session = Depends(get_db)) -> list[NotificationTemplateResponse]:
    rows = db.query(NotificationTemplate).order_by(NotificationTemplate.created_at.desc()).all()
    return [_template_response(t) for t in rows]


@router.post("/templates", response_model=NotificationTemplateResponse, status_code=201)
def create_template(
    body: NotificationTemplateCreate, admin: Profile = Depends(require_admin), db: Session = Depends(get_db)
) -> NotificationTemplateResponse:
    template = NotificationTemplate(
        name=body.name, trigger_event=body.trigger_event, subject=body.subject, body_html=body.body_html,
        created_by=admin.id,
    )
    db.add(template)
    db.flush()
    log_admin_action(db, admin.id, "notification_template.create", "notification_template", str(template.id))
    db.commit()
    db.refresh(template)
    return _template_response(template)


@router.patch("/templates/{template_id}", response_model=NotificationTemplateResponse)
def update_template(
    template_id: uuid.UUID, body: NotificationTemplateUpdate,
    admin: Profile = Depends(require_admin), db: Session = Depends(get_db),
) -> NotificationTemplateResponse:
    template = db.get(NotificationTemplate, template_id)
    if template is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such template."})
    if body.name is not None:
        template.name = body.name
    if body.trigger_event is not None:
        template.trigger_event = body.trigger_event
    if body.subject is not None:
        template.subject = body.subject
    if body.body_html is not None:
        template.body_html = body.body_html
    if body.is_active is not None:
        template.is_active = body.is_active
    log_admin_action(db, admin.id, "notification_template.update", "notification_template", str(template.id))
    db.commit()
    db.refresh(template)
    return _template_response(template)


def _target_label(db: Session, target_type: str, target_id: uuid.UUID | None) -> str:
    if target_type == "all":
        return "All students"
    if target_type == "batch":
        batch = db.get(Batch, target_id)
        return f"Batch: {batch.name}" if batch else "Batch: (deleted)"
    student = db.get(Profile, target_id)
    return student.full_name if student else "(unknown student)"


def _list_item(db: Session, n: Notification, deliveries: list[NotificationDelivery], sent_by_name: str) -> NotificationListItem:
    return NotificationListItem(
        id=str(n.id), subject=n.subject, target_type=n.target_type, target_id=str(n.target_id) if n.target_id else None,
        target_label=_target_label(db, n.target_type, n.target_id), sent_by_name=sent_by_name,
        recipient_count=len(deliveries), sent_count=sum(1 for d in deliveries if d.status in ("sent", "read")),
        failed_count=sum(1 for d in deliveries if d.status == "failed"),
        read_count=sum(1 for d in deliveries if d.status == "read"), created_at=n.created_at,
    )


@router.get("", response_model=Page[NotificationListItem])
def list_notifications(
    params: PageParams = Depends(), admin: Profile = Depends(require_admin), db: Session = Depends(get_db),
) -> Page[NotificationListItem]:
    query = db.query(Notification)
    total = query.count()
    rows = query.order_by(Notification.created_at.desc()).offset(params.offset).limit(params.page_size).all()

    admin_name_by_id = (
        {p.id: p.full_name for p in db.query(Profile).filter(Profile.id.in_([n.sent_by for n in rows])).all()}
        if rows else {}
    )
    deliveries_by_notification: dict[uuid.UUID, list[NotificationDelivery]] = {n.id: [] for n in rows}
    if rows:
        for d in db.query(NotificationDelivery).filter(NotificationDelivery.notification_id.in_([n.id for n in rows])).all():
            deliveries_by_notification[d.notification_id].append(d)

    return Page(
        items=[
            _list_item(db, n, deliveries_by_notification[n.id], admin_name_by_id.get(n.sent_by, "Unknown"))
            for n in rows
        ],
        total=total, page=params.page, page_size=params.page_size,
    )


@router.get("/{notification_id}", response_model=NotificationDetail)
def get_notification(
    notification_id: uuid.UUID, admin: Profile = Depends(require_admin), db: Session = Depends(get_db),
) -> NotificationDetail:
    n = db.get(Notification, notification_id)
    if n is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such notification."})
    deliveries = db.query(NotificationDelivery).filter(NotificationDelivery.notification_id == n.id).all()
    student_name_by_id = (
        {p.id: p.full_name for p in db.query(Profile).filter(Profile.id.in_([d.student_id for d in deliveries])).all()}
        if deliveries else {}
    )
    sent_by = db.get(Profile, n.sent_by)
    base = _list_item(db, n, deliveries, sent_by.full_name if sent_by else "Unknown")
    return NotificationDetail(
        **base.model_dump(), body_html=n.body_html,
        deliveries=[
            NotificationDeliveryItem(
                id=str(d.id), student_id=str(d.student_id), student_name=student_name_by_id.get(d.student_id, "Unknown"),
                status=d.status, error_message=d.error_message, sent_at=d.sent_at, read_at=d.read_at,
            )
            for d in deliveries
        ],
    )


@router.post("/send", response_model=NotificationDetail, status_code=201)
def send_notification_endpoint(
    body: SendNotificationRequest, admin: Profile = Depends(require_admin), db: Session = Depends(get_db),
) -> NotificationDetail:
    try:
        notification = send_notification(
            db, admin.id, target_type=body.target_type,
            target_id=uuid.UUID(body.target_id) if body.target_id else None,
            template_id=uuid.UUID(body.template_id) if body.template_id else None,
            subject=body.subject, body_html=body.body_html,
        )
    except TargetNotFoundError as exc:
        raise HTTPException(status_code=422, detail={"code": "invalid_target", "message": str(exc)}) from exc
    except TemplateNotFoundError as exc:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": str(exc)}) from exc

    log_admin_action(
        db, admin.id, "notification.send", "notification", str(notification.id),
        {"target_type": body.target_type, "target_id": body.target_id},
    )
    db.commit()
    return get_notification(notification.id, admin=admin, db=db)


# --- Student-facing: this student's own delivery log + read status ---


@student_router.get("/mine", response_model=list[StudentNotificationItem])
def list_my_notifications(
    student: Profile = Depends(require_role("student")), db: Session = Depends(get_db),
) -> list[StudentNotificationItem]:
    rows = (
        db.query(NotificationDelivery, Notification)
        .join(Notification, Notification.id == NotificationDelivery.notification_id)
        .filter(NotificationDelivery.student_id == student.id, NotificationDelivery.status.in_(("sent", "read")))
        .order_by(NotificationDelivery.sent_at.desc())
        .all()
    )
    return [
        StudentNotificationItem(
            id=str(delivery.id), subject=notification.subject, body_html=notification.body_html,
            status=delivery.status, sent_at=delivery.sent_at, read_at=delivery.read_at,
        )
        for delivery, notification in rows
    ]


@student_router.post("/{delivery_id}/read", response_model=StudentNotificationItem)
def mark_notification_read(
    delivery_id: uuid.UUID, student: Profile = Depends(require_role("student")), db: Session = Depends(get_db),
) -> StudentNotificationItem:
    try:
        delivery = mark_delivery_read(db, student.id, delivery_id)
    except TargetNotFoundError as exc:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": str(exc)}) from exc
    notification = db.get(Notification, delivery.notification_id)
    return StudentNotificationItem(
        id=str(delivery.id), subject=notification.subject, body_html=notification.body_html,
        status=delivery.status, sent_at=delivery.sent_at, read_at=delivery.read_at,
    )
