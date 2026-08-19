"""One-off: compute Learning DNA topic_mastery for every already-submitted
attempt that predates this feature. Going forward, finalize_attempt does
this automatically on every new submission — this script only needs to
run once, against existing historical data.

Safe to re-run: recompute_topic_mastery_for_attempt always recomputes a
topic's mastery from that student's full history, not just one attempt,
so calling it once per historical attempt just re-derives the same
end state repeatedly rather than accumulating anything incorrectly.
"""

from app.core.db import SessionLocal
from app.tests.models import Attempt
from app.analytics.mastery import recompute_topic_mastery_for_attempt


def backfill() -> None:
    db = SessionLocal()
    try:
        attempts = db.query(Attempt).filter(Attempt.status == "submitted").all()
        print(f"Found {len(attempts)} submitted attempt(s).")
        for i, attempt in enumerate(attempts, 1):
            recompute_topic_mastery_for_attempt(db, attempt)
            print(f"  [{i}/{len(attempts)}] recomputed for attempt {attempt.id}")
        print("Done.")
    finally:
        db.close()


if __name__ == "__main__":
    backfill()
