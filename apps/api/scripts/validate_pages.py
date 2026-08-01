"""Run validation for only the questions on specific pages of an upload —
not the general "every unvalidated question" scope that admin.schemas'
ValidationJob endpoints use.

Exists because the real baseline (upload e790b4be-...) has never had
validation run against ANY of its questions — a general upload-scoped
ValidationJob would sweep in all 180, not just the 39 questions backfilled
by scripts/backfill_missing_pages.py. This scopes explicitly to those pages'
questions instead, reusing the exact same scoring/persistence logic
(app/ai_pipeline/validation_service.py's apply_validation_result) as a real
job would. No ValidationJob row is created — this is a scoped, one-off
catch-up run, same reasoning as backfill_missing_pages.py not creating a new
ExtractionJob row.

    python -m scripts.validate_pages --upload-id <uuid> --pages 3,13,14,17
"""

import argparse
import sys
import uuid

from sqlalchemy.orm import selectinload

from app.ai_pipeline.validation_service import _to_pending, _validate_one, apply_validation_result
from app.core.config import get_settings
from app.core.db import SessionLocal
from app.core.parallel import run_concurrent
from app.questions.ingestion_models import Upload
from app.questions.models import Question


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--upload-id", required=True)
    parser.add_argument("--pages", required=True, help="Comma-separated page numbers, e.g. 3,13,14,17")
    args = parser.parse_args()

    upload_id = uuid.UUID(args.upload_id)
    page_numbers = [int(p) for p in args.pages.split(",")]
    settings = get_settings()

    db = SessionLocal()
    try:
        if db.get(Upload, upload_id) is None:
            print(f"FAIL: no such upload {upload_id}")
            return 1

        questions = (
            db.query(Question)
            .options(selectinload(Question.options))
            .filter(
                Question.upload_id == upload_id,
                Question.source_page_number.in_(page_numbers),
                Question.validation_confidence.is_(None),
            )
            .order_by(Question.source_page_number, Question.source_question_number)
            .all()
        )
        print(f"Validating {len(questions)} question(s) on page(s) {page_numbers}")
        if not questions:
            return 0

        by_id = {q.id: q for q in questions}
        pending = [_to_pending(q) for q in questions]

        done = 0
        failed: list[str] = []
        for r in run_concurrent(
            pending,
            _validate_one,
            max_workers=settings.ai_pipeline_max_workers,
            max_retries=2,
        ):
            pending_q = r.item
            question = by_id[pending_q.id]
            if r.ok:
                apply_validation_result(question, r.result["result"], r.result["model_used"])
                db.commit()
                done += 1
                print(f"Q{question.source_question_number}: validation_confidence={question.validation_confidence:.2f} "
                      f"({r.attempts} attempt(s))")
            else:
                failed.append(str(question.source_question_number))
                print(f"Q{question.source_question_number}: FAILED after {r.attempts} attempt(s): {r.error}")

        print(f"\nDone: {done}/{len(questions)} validated.")
        if failed:
            print(f"Still failing: {failed}")
            return 1
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
