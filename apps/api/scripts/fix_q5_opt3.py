"""One-off: Q5 option 3 was left as "[M^0 L^0 T^0]" (a vision-draft misread
— identical to option 1) after the draft was applied in the editor. The
source paper (page 2) has "[M^1 L^0 T^0]". Q5 is already
approved/verified; this only corrects that one option's content.

    python -m scripts.fix_q5_opt3            # show before/after
    python -m scripts.fix_q5_opt3 --apply
"""

import argparse
import sys

import app.questions.ingestion_models  # noqa: F401
import app.questions.source_document_models  # noqa: F401
from app.core.db import SessionLocal
from app.questions.models import Option, Question

CORRECT = "[M^1 L^0 T^0]"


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
        q = (
            db.query(Question)
            .filter(Question.question_number == 5, Question.extra["pdf_ingest"].isnot(None))
            .one()
        )
        opts = sorted(q.options, key=lambda o: o.order_index)
        print(f"Q5  status={q.status}")
        for o in opts:
            print(f"  ({o.order_index}){'*' if o.is_correct else ' '} {o.content!r}")

        opt3 = next(o for o in opts if o.order_index == 3)
        if opt3.content == CORRECT:
            print("\nAlready correct — nothing to do.")
            return 0
        print(f"\nchange option 3:  {opt3.content!r}  ->  {CORRECT!r}")
        print("no other field touched (is_correct, status, verification, other options — unchanged)")

        if not args.apply:
            print("\nDRY RUN — re-run with --apply.")
            return 0

        db.query(Option).filter(Option.id == opt3.id).update({"content": CORRECT})
        db.commit()
        db.refresh(q)
        print("\nAPPLIED:")
        for o in sorted(q.options, key=lambda o: o.order_index):
            print(f"  ({o.order_index}){'*' if o.is_correct else ' '} {o.content!r}")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
