from datetime import datetime

from pydantic import BaseModel


class BookmarkToggleRequest(BaseModel):
    question_id: str
    # Best-effort — validated server-side against the requesting student's
    # own tests in service.py; a bad/foreign/missing value is silently
    # dropped rather than failing the whole bookmark action (see that
    # function's docstring for why).
    source_test_id: str | None = None


class BookmarkToggleResponse(BaseModel):
    # True if this call created the bookmark, False if it removed an
    # existing one — the one real toggle result a client needs to update
    # its own UI state.
    bookmarked: bool
    question_id: str


class BookmarkItem(BaseModel):
    id: str
    question_id: str
    source_test_id: str | None
    created_at: datetime
    # Denormalized read-only from the joined Question row at request time
    # — never copied into the bookmarks table itself, so this can never go
    # stale relative to the real question.
    subject: str | None
    chapter: str | None
    topic: str | None
    difficulty: str | None
    question_type: str
    stem_text: str | None


class BookmarkListResponse(BaseModel):
    items: list[BookmarkItem]
    total: int
