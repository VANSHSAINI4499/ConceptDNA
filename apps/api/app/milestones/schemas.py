from datetime import datetime
from typing import Literal

from pydantic import BaseModel

# "locked": comes after a not-yet-cleared predecessor.
# "available": unlocked, never attempted.
# "not_cleared": unlocked, attempted, no passing score yet — retriable.
# "cleared": unlocked, at least one submitted attempt >= pass_threshold.
MilestoneStatusLiteral = Literal["locked", "available", "not_cleared", "cleared"]


class MilestoneProgressItem(BaseModel):
    sequence_order: int
    name: str
    status: MilestoneStatusLiteral
    total_marks: int
    pass_threshold: int
    # None only when status is "locked" or "available" (nothing attempted
    # yet) — never a fabricated 0.
    best_score: float | None
    attempts: int
    # When this milestone was actually cleared (the earliest submitted
    # attempt reaching pass_threshold) — None unless status == "cleared".
    completed_at: datetime | None
    # The real Test this milestone's best score came from, so the
    # frontend can link to its actual Test Performance Report.
    best_attempt_test_id: str | None


class MilestoneProgressResponse(BaseModel):
    items: list[MilestoneProgressItem]
    # The next actionable milestone (status "available" or "not_cleared")
    # — None only once every configured milestone is cleared.
    current_sequence_order: int | None


class MilestoneStartResponse(BaseModel):
    test_id: str
