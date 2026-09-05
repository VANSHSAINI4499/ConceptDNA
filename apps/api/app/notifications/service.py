import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.auth.models import Profile
from app.notifications.models import Notification, NotificationDelivery, NotificationTemplate
from app.services.email import EmailError, send_email
from app.students.models import Batch


class TargetNotFoundError(Exception):
    pass


class TemplateNotFoundError(Exception):
    pass


def _resolve_recipients(db: Session, target_type: str, target_id: uuid.UUID | None) -> list[Profile]:
    query = db.query(Profile).filter(Profile.role == "student", Profile.is_active.is_(True))
    if target_type == "student":
        student = db.get(Profile, target_id)
        if student is None or student.role != "student":
            raise TargetNotFoundError("No such student.")
        return [student]
    if target_type == "batch":
        batch = db.get(Batch, target_id)
        if batch is None:
            raise TargetNotFoundError("No such batch.")
        return query.filter(Profile.batch_id == target_id).all()
    return query.all()  # "all"


def send_notification(
    db: Session,
    admin_id: uuid.UUID,
    *,
    target_type: str,
    target_id: uuid.UUID | None,
    template_id: uuid.UUID | None,
    subject: str | None,
    body_html: str | None,
) -> Notification:
    """A real, synchronous send to every resolved recipient — never a
    queued job. One recipient's failure (e.g. Resend not configured in
    this environment) never blocks another's; each gets its own
    NotificationDelivery row recording exactly what happened to it."""
    if template_id is not None:
        template = db.get(NotificationTemplate, template_id)
        if template is None:
            raise TemplateNotFoundError("No such template.")
        subject = subject or template.subject
        body_html = body_html or template.body_html

    recipients = _resolve_recipients(db, target_type, target_id)

    notification = Notification(
        template_id=template_id, subject=subject, body_html=body_html,
        target_type=target_type, target_id=target_id, sent_by=admin_id,
    )
    db.add(notification)
    db.flush()

    for student in recipients:
        try:
            send_email(to=student.email, subject=subject, html=body_html)
            db.add(NotificationDelivery(notification_id=notification.id, student_id=student.id, status="sent"))
        except EmailError as exc:
            db.add(
                NotificationDelivery(
                    notification_id=notification.id, student_id=student.id, status="failed", error_message=str(exc),
                )
            )

    db.commit()
    db.refresh(notification)
    return notification


def mark_delivery_read(db: Session, student_id: uuid.UUID, delivery_id: uuid.UUID) -> NotificationDelivery:
    delivery = (
        db.query(NotificationDelivery)
        .filter(NotificationDelivery.id == delivery_id, NotificationDelivery.student_id == student_id)
        .one_or_none()
    )
    if delivery is None:
        raise TargetNotFoundError("No such notification.")
    if delivery.status == "sent":
        delivery.status = "read"
        delivery.read_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(delivery)
    return delivery
