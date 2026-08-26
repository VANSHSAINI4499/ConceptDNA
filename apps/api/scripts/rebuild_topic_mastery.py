"""Repairs stale TopicMastery snapshots — the safe, idempotent recovery
tool for app/analytics/mastery.py's rebuild_topic_mastery (data-consistency
audit, 2026-08-28). Recomputes every affected student's TopicMastery rows
straight from their real, current AttemptAnswer history: a row whose
attempts still exist gets a correct, up-to-date snapshot; a row whose
backing attempts are gone entirely gets deleted rather than left
describing something that no longer happened.

Safe to re-run: rebuild_topic_mastery is a pure function of whatever
Attempt/AttemptAnswer/Question rows currently exist — running it twice in
a row (for the same student) produces the same end state.

Usage (from apps/api):
    python -m scripts.rebuild_topic_mastery student@example.com
    python -m scripts.rebuild_topic_mastery --all
"""

import sys

from app.analytics.mastery import rebuild_topic_mastery
from app.auth.models import Profile
from app.core.db import SessionLocal


def main() -> None:
    if len(sys.argv) != 2:
        print("Usage: python -m scripts.rebuild_topic_mastery <email> | --all")
        sys.exit(1)

    db = SessionLocal()
    try:
        if sys.argv[1] == "--all":
            students = db.query(Profile).filter_by(role="student").all()
        else:
            student = db.query(Profile).filter_by(email=sys.argv[1]).one_or_none()
            if student is None:
                print(f"No profile found for {sys.argv[1]}")
                sys.exit(1)
            students = [student]

        for student in students:
            rebuild_topic_mastery(db, student.id)
            print(f"Rebuilt topic_mastery for {student.email}")
        print(f"Done — {len(students)} student(s).")
    finally:
        db.close()


if __name__ == "__main__":
    main()
