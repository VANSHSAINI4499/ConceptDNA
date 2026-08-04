import logging
import time

from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings

logger = logging.getLogger("conceptdna.db")

settings = get_settings()
engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# Real, live-observed failure mode (2026-08-03): a long-running job (answer-key
# generation, similarly classification/validation) holds one Session — and
# therefore one checked-out DBAPI connection — open for hours, committing
# once per item. `pool_pre_ping` only re-validates a connection at checkout
# time; it never gets a chance to catch a connection Supabase's pooler closes
# server-side mid-session during the long idle gaps a slow, fallback-cascading
# Gemini call creates between commits. The next `db.commit()` then fails hard
# with `OperationalError: server closed the connection unexpectedly` and
# aborts the whole job, discarding an item's already-computed AI result.
# `db.rollback()` discards the dead connection; SQLAlchemy transparently
# checks out a fresh one (re-validated by `pool_pre_ping`) on the next
# operation, so a retried commit succeeds. Same "retry only the specific
# known-transient condition" philosophy as storage.py's `_with_retry`.
_MAX_COMMIT_ATTEMPTS = 3
_COMMIT_BACKOFF_SECONDS = 1.0


def commit_with_retry(db: Session) -> None:
    for attempt in range(1, _MAX_COMMIT_ATTEMPTS + 1):
        try:
            db.commit()
            return
        except OperationalError as exc:
            db.rollback()
            if attempt == _MAX_COMMIT_ATTEMPTS:
                raise
            logger.warning(
                "DB commit transient failure (attempt %s/%s): %s",
                attempt, _MAX_COMMIT_ATTEMPTS, exc,
            )
            time.sleep(_COMMIT_BACKOFF_SECONDS * attempt)
