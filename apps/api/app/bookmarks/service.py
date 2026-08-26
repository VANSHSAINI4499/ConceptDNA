import uuid

from sqlalchemy.orm import Session

from app.bookmarks.models import Bookmark
from app.questions.models import Question
from app.tests.models import Test


def _validated_source_test_id(db: Session, student_id: uuid.UUID, source_test_id: uuid.UUID | None) -> uuid.UUID | None:
    """Best-effort context, not a required field — a source_test_id that
    doesn't exist or doesn't belong to this student is dropped silently
    rather than rejecting the whole bookmark action (Rules.md's "server is
    the source of truth" is about never trusting the value, not about
    treating optional metadata as fatal). This also prevents a student
    from attaching another student's test id to their own bookmark.
    """
    if source_test_id is None:
        return None
    test = db.get(Test, source_test_id)
    if test is None or test.student_id != student_id:
        return None
    return source_test_id


def toggle_bookmark(
    db: Session, student_id: uuid.UUID, question_id: uuid.UUID, source_test_id: uuid.UUID | None
) -> bool:
    """Create → True, remove → False. One row per (student, question) —
    see Bookmark's unique constraint; this existence check is what makes a
    second call for the same pair remove instead of erroring on a
    duplicate-key violation.
    """
    existing = db.query(Bookmark).filter_by(student_id=student_id, question_id=question_id).one_or_none()
    if existing is not None:
        db.delete(existing)
        db.commit()
        return False

    bookmark = Bookmark(
        student_id=student_id,
        question_id=question_id,
        source_test_id=_validated_source_test_id(db, student_id, source_test_id),
    )
    db.add(bookmark)
    db.commit()
    return True


def list_student_bookmarks(db: Session, student_id: uuid.UUID) -> list[tuple[Bookmark, Question]]:
    """Newest-first. Filtered strictly by student_id (the authenticated
    Profile.id, the same identity every other student-facing route already
    filters by) — one student can never see another's bookmarks."""
    return (
        db.query(Bookmark, Question)
        .join(Question, Bookmark.question_id == Question.id)
        .filter(Bookmark.student_id == student_id)
        .order_by(Bookmark.created_at.desc())
        .all()
    )
