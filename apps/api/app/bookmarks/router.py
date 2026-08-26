import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth.models import Profile
from app.bookmarks.schemas import BookmarkItem, BookmarkListResponse, BookmarkToggleRequest, BookmarkToggleResponse
from app.bookmarks.service import list_student_bookmarks, toggle_bookmark
from app.core.db import get_db
from app.core.security import require_active_plan
from app.questions.models import Question

router = APIRouter(prefix="/bookmarks", tags=["bookmarks"])


@router.post("/toggle", response_model=BookmarkToggleResponse)
def toggle_bookmark_endpoint(
    body: BookmarkToggleRequest,
    student: Profile = Depends(require_active_plan),
    db: Session = Depends(get_db),
) -> BookmarkToggleResponse:
    try:
        question_id = uuid.UUID(body.question_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail={"code": "invalid_question_id", "message": str(exc)}) from exc

    # Same invariant every other student-facing route enforces (Rules.md):
    # a Student may only ever interact with an approved question — bookmarking
    # a pending_review/rejected one isn't a real use case and would just be
    # a way to probe for question IDs that don't belong in front of students yet.
    question = db.get(Question, question_id)
    if question is None or question.status != "approved":
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such question."})

    source_test_id = None
    if body.source_test_id is not None:
        try:
            source_test_id = uuid.UUID(body.source_test_id)
        except ValueError as exc:
            raise HTTPException(
                status_code=400, detail={"code": "invalid_test_id", "message": str(exc)}
            ) from exc

    bookmarked = toggle_bookmark(db, student.id, question_id, source_test_id)
    return BookmarkToggleResponse(bookmarked=bookmarked, question_id=str(question_id))


@router.get("", response_model=BookmarkListResponse)
def list_bookmarks(
    student: Profile = Depends(require_active_plan),
    db: Session = Depends(get_db),
) -> BookmarkListResponse:
    rows = list_student_bookmarks(db, student.id)
    items = [
        BookmarkItem(
            id=str(bookmark.id),
            question_id=str(bookmark.question_id),
            source_test_id=str(bookmark.source_test_id) if bookmark.source_test_id else None,
            created_at=bookmark.created_at,
            subject=question.subject,
            chapter=question.chapter,
            topic=question.topic,
            difficulty=question.difficulty,
            question_type=question.question_type,
            stem_text=question.stem_text,
        )
        for bookmark, question in rows
    ]
    return BookmarkListResponse(items=items, total=len(items))
