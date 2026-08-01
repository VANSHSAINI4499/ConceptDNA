"""One-off, targeted correction for the real baseline's Q180.

Audit (scripts/extraction_quality_report.py) flagged Q180 as a
match_following table-extraction failure: structured_data had {"rows": [...]}
instead of the contracted {"list_i", "list_ii"}. Inspecting the actual data
shows this isn't a malformed match_following at all — it's a single 4-row
table (I-IV, each a tissue/class/function triple) with options like "I and II
only", i.e. the exact shape of multi_statement_count (several numbered
statements; options select which combination is correct), which the schema
already supports. The content itself was extracted correctly and is already
fully readable in stem_text — the only defect is the question_type label.

Not exposed via the Admin PATCH endpoint (QuestionUpdate has no
question_type field) or via re-extraction (page 18 already has full,
correct coverage and its other 5 questions are already classified — a
re-extract would needlessly discard that). A direct, minimal, single-row
correction instead.

    python -m scripts.fix_question_180 --upload-id <uuid>
"""

import argparse
import sys
import uuid

from app.core.db import SessionLocal
from app.questions import ingestion_models  # noqa: F401 - registers Upload for the questions.upload_id FK
from app.questions.models import Question


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--upload-id", required=True)
    args = parser.parse_args()

    upload_id = uuid.UUID(args.upload_id)
    db = SessionLocal()
    try:
        q = db.query(Question).filter_by(upload_id=upload_id, source_question_number=180).first()
        if q is None:
            print("FAIL: Q180 not found for this upload")
            return 1
        if q.question_type != "match_following":
            print(f"FAIL: expected question_type='match_following', found '{q.question_type}' — "
                  "already fixed, or this isn't the row the audit flagged. Not touching it.")
            return 1

        print(f"Before: question_type={q.question_type}, "
              f"structured_data_keys={list((q.extra or {}).get('structured_data', {}).keys())}")

        q.question_type = "multi_statement_count"
        extra = dict(q.extra or {})
        extra["structured_data"] = {}
        q.extra = extra
        db.commit()

        db.refresh(q)
        print(f"After:  question_type={q.question_type}, "
              f"structured_data_keys={list((q.extra or {}).get('structured_data', {}).keys())}")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
