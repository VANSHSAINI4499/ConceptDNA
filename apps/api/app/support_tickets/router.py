import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.audit.service import log_admin_action
from app.auth.models import Profile
from app.core.db import get_db
from app.core.pagination import Page, PageParams
from app.core.security import require_admin, require_role
from app.support_tickets.models import SupportTicket, SupportTicketMessage
from app.support_tickets.schemas import (
    CreateTicketRequest,
    ReplyRequest,
    TicketDetail,
    TicketListItem,
    TicketMessageItem,
    UpdateTicketRequest,
)
from app.support_tickets.service import TicketNotFoundError, add_message, create_ticket, update_ticket

router = APIRouter(prefix="/admin/support-tickets", tags=["support-tickets"])
student_router = APIRouter(prefix="/support-tickets", tags=["support-tickets"])


def _list_item(db: Session, t: SupportTicket, student_name: str, assigned_to_name: str | None) -> TicketListItem:
    return TicketListItem(
        id=str(t.id), student_id=str(t.student_id), student_name=student_name, subject=t.subject, status=t.status,
        priority=t.priority, assigned_to=str(t.assigned_to) if t.assigned_to else None,
        assigned_to_name=assigned_to_name, sla_due_at=t.sla_due_at, resolved_at=t.resolved_at,
        created_at=t.created_at, updated_at=t.updated_at,
    )


def _messages(db: Session, ticket_id: uuid.UUID) -> list[TicketMessageItem]:
    rows = (
        db.query(SupportTicketMessage).filter(SupportTicketMessage.ticket_id == ticket_id)
        .order_by(SupportTicketMessage.created_at.asc()).all()
    )
    sender_name_by_id = (
        {p.id: p.full_name for p in db.query(Profile).filter(Profile.id.in_([m.sender_id for m in rows])).all()}
        if rows else {}
    )
    return [
        TicketMessageItem(
            id=str(m.id), sender_id=str(m.sender_id), sender_name=sender_name_by_id.get(m.sender_id, "Unknown"),
            sender_role=m.sender_role, body=m.body, created_at=m.created_at,
        )
        for m in rows
    ]


# --- Admin ---


@router.get("", response_model=Page[TicketListItem])
def list_tickets(
    status: str | None = Query(default=None), priority: str | None = Query(default=None),
    params: PageParams = Depends(), admin: Profile = Depends(require_admin), db: Session = Depends(get_db),
) -> Page[TicketListItem]:
    query = db.query(SupportTicket)
    if status is not None:
        query = query.filter(SupportTicket.status == status)
    if priority is not None:
        query = query.filter(SupportTicket.priority == priority)
    total = query.count()
    rows = query.order_by(SupportTicket.created_at.desc()).offset(params.offset).limit(params.page_size).all()

    student_name_by_id = (
        {p.id: p.full_name for p in db.query(Profile).filter(Profile.id.in_([t.student_id for t in rows])).all()}
        if rows else {}
    )
    admin_ids = [t.assigned_to for t in rows if t.assigned_to]
    admin_name_by_id = (
        {p.id: p.full_name for p in db.query(Profile).filter(Profile.id.in_(admin_ids)).all()} if admin_ids else {}
    )
    return Page(
        items=[
            _list_item(db, t, student_name_by_id.get(t.student_id, "Unknown"), admin_name_by_id.get(t.assigned_to))
            for t in rows
        ],
        total=total, page=params.page, page_size=params.page_size,
    )


@router.get("/{ticket_id}", response_model=TicketDetail)
def get_ticket(ticket_id: uuid.UUID, admin: Profile = Depends(require_admin), db: Session = Depends(get_db)) -> TicketDetail:
    t = db.get(SupportTicket, ticket_id)
    if t is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such ticket."})
    student = db.get(Profile, t.student_id)
    assigned = db.get(Profile, t.assigned_to) if t.assigned_to else None
    base = _list_item(db, t, student.full_name if student else "Unknown", assigned.full_name if assigned else None)
    return TicketDetail(**base.model_dump(), messages=_messages(db, t.id))


@router.post("/{ticket_id}/reply", response_model=TicketDetail)
def reply_to_ticket(
    ticket_id: uuid.UUID, body: ReplyRequest, admin: Profile = Depends(require_admin), db: Session = Depends(get_db),
) -> TicketDetail:
    try:
        add_message(db, ticket_id, admin.id, "admin", body.body)
    except TicketNotFoundError as exc:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": str(exc)}) from exc
    log_admin_action(db, admin.id, "support_ticket.reply", "support_ticket", str(ticket_id))
    db.commit()
    return get_ticket(ticket_id, admin=admin, db=db)


@router.patch("/{ticket_id}", response_model=TicketDetail)
def update_ticket_endpoint(
    ticket_id: uuid.UUID, body: UpdateTicketRequest, admin: Profile = Depends(require_admin), db: Session = Depends(get_db),
) -> TicketDetail:
    try:
        update_ticket(
            db, ticket_id, status=body.status, priority=body.priority,
            assigned_to=uuid.UUID(body.assigned_to) if body.assigned_to else None,
        )
    except TicketNotFoundError as exc:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": str(exc)}) from exc
    log_admin_action(
        db, admin.id, "support_ticket.update", "support_ticket", str(ticket_id),
        {"status": body.status, "priority": body.priority, "assigned_to": body.assigned_to},
    )
    db.commit()
    return get_ticket(ticket_id, admin=admin, db=db)


# --- Student-facing ---


@student_router.get("/mine", response_model=list[TicketListItem])
def list_my_tickets(student: Profile = Depends(require_role("student")), db: Session = Depends(get_db)) -> list[TicketListItem]:
    rows = db.query(SupportTicket).filter(SupportTicket.student_id == student.id).order_by(SupportTicket.created_at.desc()).all()
    admin_ids = [t.assigned_to for t in rows if t.assigned_to]
    admin_name_by_id = (
        {p.id: p.full_name for p in db.query(Profile).filter(Profile.id.in_(admin_ids)).all()} if admin_ids else {}
    )
    return [_list_item(db, t, student.full_name, admin_name_by_id.get(t.assigned_to)) for t in rows]


@student_router.get("/{ticket_id}", response_model=TicketDetail)
def get_my_ticket(
    ticket_id: uuid.UUID, student: Profile = Depends(require_role("student")), db: Session = Depends(get_db),
) -> TicketDetail:
    t = db.get(SupportTicket, ticket_id)
    if t is None or t.student_id != student.id:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such ticket."})
    assigned = db.get(Profile, t.assigned_to) if t.assigned_to else None
    base = _list_item(db, t, student.full_name, assigned.full_name if assigned else None)
    return TicketDetail(**base.model_dump(), messages=_messages(db, t.id))


@student_router.post("", response_model=TicketDetail, status_code=201)
def create_ticket_endpoint(
    body: CreateTicketRequest, student: Profile = Depends(require_role("student")), db: Session = Depends(get_db),
) -> TicketDetail:
    ticket = create_ticket(db, student.id, body.subject, body.body, body.priority)
    base = _list_item(db, ticket, student.full_name, None)
    return TicketDetail(**base.model_dump(), messages=_messages(db, ticket.id))


@student_router.post("/{ticket_id}/reply", response_model=TicketDetail)
def reply_to_my_ticket(
    ticket_id: uuid.UUID, body: ReplyRequest, student: Profile = Depends(require_role("student")), db: Session = Depends(get_db),
) -> TicketDetail:
    t = db.get(SupportTicket, ticket_id)
    if t is None or t.student_id != student.id:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such ticket."})
    add_message(db, ticket_id, student.id, "student", body.body)
    return get_my_ticket(ticket_id, student=student, db=db)
