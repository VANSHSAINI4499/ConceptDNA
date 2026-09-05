from typing import Generic, TypeVar

from fastapi import Query
from pydantic import BaseModel

T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    """Shared response envelope (ADMIN_PANEL_BUILD.md Phase 2) — the exact
    {items, total, page, page_size} shape admin/schemas.py's PaginatedQuestions
    already used before this existed. New paginated endpoints return
    Page[SomeItem] instead of hand-rolling the same four fields again.
    """

    items: list[T]
    total: int
    page: int
    page_size: int


class PageParams:
    """Shared page/page_size query-param dependency — same defaults and
    bounds every existing paginated admin endpoint already uses (see
    admin/router.py's list_questions: page>=1 default 1, 1<=page_size<=100
    default 20). Depend on this instead of redeclaring the two Query(...)
    params on every new list endpoint.
    """

    def __init__(
        self,
        page: int = Query(default=1, ge=1),
        page_size: int = Query(default=20, ge=1, le=100),
    ) -> None:
        self.page = page
        self.page_size = page_size

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size
