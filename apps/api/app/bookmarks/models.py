import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Bookmark(Base):
    """A student flagging a question to revisit later — question-level,
    server-persisted (Phase 2, phases_of_question.md). Never a separate
    copy of the question's own data (subject/chapter/topic/difficulty
    always come from a join to `questions`) — only the fact of the
    bookmark, who made it, and optionally which test they were in.

    One row per (student, question); toggling twice can never produce a
    duplicate (see the unique constraint below, mirrored in
    app/bookmarks/service.py's own existence check before insert).
    """

    __tablename__ = "bookmarks"
    __table_args__ = (UniqueConstraint("student_id", "question_id", name="uq_bookmarks_student_question"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False
    )
    question_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("questions.id", ondelete="CASCADE"), nullable=False
    )
    # Best-effort context — which test the student was looking at when they
    # bookmarked this question. Optional: a client that doesn't have a test
    # in scope (or one that failed server-side ownership validation — see
    # service.py) simply omits it. Never required for a bookmark to exist.
    source_test_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tests.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
