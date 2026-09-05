import uuid
from datetime import datetime, timezone

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.announcements.models import Announcement
from app.auth.models import Profile


class AnnouncementNotFoundError(Exception):
    pass


def get_active_announcements_for_student(db: Session, student: Profile) -> list[Announcement]:
    """Visibility is computed live from status + the time window + real
    targeting — never a cached/precomputed flag. `published` only (a
    `scheduled` announcement whose window has started is promoted to
    `published` by publish_due_announcements below, not treated as live
    here just because starts_at has passed)."""
    now = datetime.now(timezone.utc)
    query = db.query(Announcement).filter(
        Announcement.status == "published",
        Announcement.starts_at <= now,
        or_(Announcement.ends_at.is_(None), Announcement.ends_at >= now),
    )
    target_filters = [Announcement.target_type == "all"]
    if student.batch_id:
        target_filters.append((Announcement.target_type == "batch") & (Announcement.target_batch_id == student.batch_id))
    if student.plan_id:
        target_filters.append((Announcement.target_type == "plan") & (Announcement.target_plan_id == student.plan_id))
    query = query.filter(or_(*target_filters))
    return query.order_by(Announcement.starts_at.desc()).all()


def publish_due_scheduled_announcements(db: Session) -> int:
    """A `scheduled` announcement whose starts_at has arrived becomes
    `published` — called at the top of both the admin list endpoint and
    the student active-announcements endpoint, so no separate cron/worker
    is needed for this to "just work." Returns the number promoted."""
    now = datetime.now(timezone.utc)
    result = (
        db.query(Announcement)
        .filter(Announcement.status == "scheduled", Announcement.starts_at <= now)
        .update({"status": "published"}, synchronize_session=False)
    )
    if result:
        db.commit()
    return result


def create_announcement(db: Session, admin_id: uuid.UUID, **fields) -> Announcement:
    now = datetime.now(timezone.utc)
    status = "published" if fields["starts_at"] <= now else "scheduled"
    announcement = Announcement(**fields, status=status, created_by=admin_id)
    db.add(announcement)
    db.commit()
    db.refresh(announcement)
    return announcement


def update_announcement(db: Session, announcement_id: uuid.UUID, **fields) -> Announcement:
    announcement = db.get(Announcement, announcement_id)
    if announcement is None:
        raise AnnouncementNotFoundError("No such announcement.")
    for key, value in fields.items():
        if value is not None:
            setattr(announcement, key, value)
    db.commit()
    db.refresh(announcement)
    return announcement


def archive_announcement(db: Session, announcement_id: uuid.UUID) -> Announcement:
    announcement = db.get(Announcement, announcement_id)
    if announcement is None:
        raise AnnouncementNotFoundError("No such announcement.")
    announcement.status = "archived"
    db.commit()
    db.refresh(announcement)
    return announcement
