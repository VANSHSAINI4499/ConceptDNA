import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class MilestoneConfig(Base):
    """The milestone metadata Phase 1's audit confirmed didn't exist at
    all yet — sequence, display name, size, and pass threshold for each
    Official Milestone Test. Per-student unlock/clear state is
    deliberately NOT stored here or anywhere else: it's computed fresh
    from real Test/Attempt rows every time (app/milestones/service.py's
    compute_milestone_progress) so it can never drift from what actually
    happened.

    `is_active` retires a milestone from new attempts without touching
    Test rows that already reference it by id — same pattern as
    app.billing.models.Plan.
    """

    __tablename__ = "milestone_configs"
    __table_args__ = (UniqueConstraint("sequence_order", name="uq_milestone_configs_sequence_order"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    # 1-indexed, sequential — milestone N+1 unlocks only once N is cleared
    # (app/milestones/service.py). Never reused/reordered once students
    # have real attempts against it.
    sequence_order: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    # 180 questions / 720 total marks by default — matches real NEET
    # format (DEFAULT_MARKING_SCHEME's +4 correct, app/tests/service.py).
    question_count: Mapped[int] = mapped_column(Integer, nullable=False, default=180)
    pass_threshold: Mapped[int] = mapped_column(Integer, nullable=False, default=500)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
