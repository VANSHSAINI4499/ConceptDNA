"""Reusable bounded-concurrency executor for I/O-bound AI pipeline stages.

Threaded, not async: the rest of the pipeline (SQLAlchemy, Celery) is fully
synchronous, and every stage this is meant for — Gemini vision extraction
today, question classification and any future stage (summaries, tagging, ...)
later — is I/O-bound waiting on an external API. A thread pool parallelizes
that without a bigger asyncio rewrite of the whole pipeline.

Not thread-safe by association: callers must not touch a shared SQLAlchemy
Session (or any other non-thread-safe object) from inside `fn`. Do the I/O
(API calls, object storage) in `fn`, then persist results back in the
single calling thread as they arrive.
"""

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from typing import Callable, Generic, Iterator, TypeVar

T = TypeVar("T")
R = TypeVar("R")


@dataclass
class ItemResult(Generic[T, R]):
    """One item's outcome. Always carries its original `item`/`index`, so a
    result is traceable back to what produced it regardless of the order
    results arrive in (workers finish out of order; this doesn't)."""

    index: int
    item: T
    result: R | None = None
    error: BaseException | None = None
    attempts: int = 0

    @property
    def ok(self) -> bool:
        return self.error is None


def run_concurrent(
    items: list[T],
    fn: Callable[[T], R],
    *,
    max_workers: int,
    max_retries: int = 0,
) -> Iterator[ItemResult[T, R]]:
    """Runs `fn(item)` over `items` with up to `max_workers` concurrent
    workers, retrying an item up to `max_retries` times (same `fn`, from
    scratch) on any exception before giving up on it. One item's failure —
    even after exhausting retries — never stops or skips the others.

    Yields an `ItemResult` per item as it finishes, in completion order (not
    input order) — callers that need incremental progress (e.g. committing a
    "pages done" counter as each page lands) get it for free; callers that
    need to preserve input order just key off `ItemResult.index`/`.item`.
    """
    if max_workers < 1:
        raise ValueError("max_workers must be at least 1")

    def _run_one(index: int, item: T) -> ItemResult[T, R]:
        r: ItemResult[T, R] = ItemResult(index=index, item=item)
        for attempt in range(max_retries + 1):
            r.attempts = attempt + 1
            try:
                r.result = fn(item)
                r.error = None
                return r
            except Exception as exc:  # noqa: BLE001 - captured per item, surfaced via ItemResult.error, never swallowed
                r.error = exc
        return r

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = [pool.submit(_run_one, i, item) for i, item in enumerate(items)]
        for future in as_completed(futures):
            yield future.result()
