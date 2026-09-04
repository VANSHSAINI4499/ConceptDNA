"""Set answer_key_confidence on pdf_ingest questions so the independent
verification job (select_unverified) picks them up.

For the pdf_ingest pipeline the deterministic question<->answer-key<->
solution mapping IS the answer-key stage — its confidence lives in
`answer_mapping_confidence`. The vision pipeline's verification selection
gate keys on `answer_key_confidence`, which pdf_ingest never populated.
This copies the former into the latter.

SCOPE — enforced, not just intended: the ONLY column written is
`questions.answer_key_confidence`, set equal to that row's existing
`answer_mapping_confidence`. No stem, options, is_correct, status,
verification_*, standard, subject, confidence_score, metadata — nothing
else is read for update or written. `confidence_score` is NOT recomputed
here (that only happens in the classification stage).

    python -m scripts.backfill_answer_key_confidence           # dry run, before/after sample
    python -m scripts.backfill_answer_key_confidence --apply    # write answer_key_confidence only
"""

import argparse
import sys

from sqlalchemy import update

from app.core.db import SessionLocal
from app.questions.models import Question

WRITEABLE_ATTR = "answer_key_confidence"  # the one and only column this script may touch


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="write (answer_key_confidence only); default is a dry run")
    ap.add_argument("--sample", type=int, default=12)
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    db = SessionLocal()
    try:
        rows = (
            db.query(Question)
            .filter(Question.extra["pdf_ingest"].isnot(None))
            .order_by(Question.question_number)
            .all()
        )
        need = [q for q in rows if q.answer_key_confidence is None]
        already = len(rows) - len(need)

        print(f"pdf_ingest questions:                 {len(rows)}")
        print(f"already have answer_key_confidence:   {already}")
        print(f"would be set this run:                {len(need)}")
        if not need:
            print("\nNothing to do.")
            return 0

        print(f"\nbefore -> after (only column: questions.answer_key_confidence):")
        print(f"  {'Q#':>4}  {'answer_mapping_confidence':>24}  {'answer_key_confidence':>21}")
        for q in need[: args.sample]:
            print(f"  {q.question_number:>4}  {q.answer_mapping_confidence!s:>24}  "
                  f"{q.answer_key_confidence!s:>10}  ->  {q.answer_mapping_confidence!s}")
        if len(need) > args.sample:
            print(f"  … and {len(need) - args.sample} more")

        # distribution of the value being written
        dist: dict = {}
        for q in need:
            dist[q.answer_mapping_confidence] = dist.get(q.answer_mapping_confidence, 0) + 1
        print(f"\n  value distribution (= answer_mapping_confidence): "
              f"{ {k: dist[k] for k in sorted(dist)} }")

        if not args.apply:
            print(f"\nDRY RUN — nothing written. --apply writes only questions.{WRITEABLE_ATTR}.")
            return 0

        n = 0
        for q in need:
            db.execute(
                update(Question)
                .where(Question.id == q.id)
                .values(**{WRITEABLE_ATTR: q.answer_mapping_confidence})  # explicitly the only column
            )
            n += 1
        db.commit()
        print(f"\nAPPLIED — set questions.{WRITEABLE_ATTR} on {n} row(s). No other column touched.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
