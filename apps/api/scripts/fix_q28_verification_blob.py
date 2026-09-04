"""Q28 is marked verification_status=verified / version=manual-v1 but its
extra["verification"] blob is empty {} — no method/verified_by/reason,
i.e. no audit trail of how it was verified. Its CONTENT was checked by
eye against the source question page (p.3) and solution page (p.4):
answer = option 4, (22.99 ± 0.9) m. This writes a proper record; it does
NOT change status, the answer, or any content.

    python -m scripts.fix_q28_verification_blob            # show
    python -m scripts.fix_q28_verification_blob --apply
"""

import argparse
import sys

import app.questions.ingestion_models  # noqa: F401
import app.questions.source_document_models  # noqa: F401
from app.core.db import SessionLocal
from app.questions.models import Question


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
        q = db.query(Question).filter(Question.question_number == 28,
                                      Question.extra["pdf_ingest"].isnot(None)).one()
        extra = dict(q.extra or {})
        print("current extra['verification']:", extra.get("verification"))
        if extra.get("verification"):
            print("already populated — nothing to do.")
            return 0
        blob = {
            "status": "verified",
            "method": "content_verified_from_source",
            "verified_by": None,
            "verified_at": q.verified_at.isoformat() if q.verified_at else None,
            "reason": "Content (stem, options, correct answer, explanation) verified by eye against "
                      "the source question page and solution page; answer = option 4, (22.99 +/- 0.9) m. "
                      "Backfilled: this row was flagged verified with no provenance recorded.",
        }
        print("would write:", blob)
        if not args.apply:
            print("\nDRY RUN — re-run with --apply.")
            return 0
        extra["verification"] = blob
        q.extra = extra
        db.commit()
        print("\nAPPLIED — verification blob recorded. status/answer/content unchanged.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
