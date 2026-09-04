"""Q11, Q12, Q17 were classified with chapter "Units and Measurements,
Mathematical Tools" — the model returned the paper's whole section title
instead of one chapter. All three are pure algebra (A.P. term, quadratic
roots) → chapter is "Mathematical Tools" (their `topic` already says so).
Only questions.chapter changes.

    python -m scripts.fix_bad_chapters_q11_q12_q17            # show
    python -m scripts.fix_bad_chapters_q11_q12_q17 --apply
"""

import argparse
import sys

import app.questions.ingestion_models  # noqa: F401
import app.questions.source_document_models  # noqa: F401
from app.core.db import SessionLocal
from app.questions.models import Question

CANON = "Mathematical Tools"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    db = SessionLocal()
    try:
        rows = db.query(Question).filter(Question.question_number.in_([11, 12, 17]),
                                         Question.extra["pdf_ingest"].isnot(None)).all()
        for q in rows:
            print(f"Q{q.question_number}: chapter {q.chapter!r} -> {CANON!r}  (topic={q.topic!r}, subject={q.subject})")
            if args.apply:
                q.chapter = CANON
        if not args.apply:
            print("\nDRY RUN — re-run with --apply.")
            return 0
        db.commit()
        print(f"\nAPPLIED — chapter set to {CANON!r} on {len(rows)} question(s). Nothing else touched.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
