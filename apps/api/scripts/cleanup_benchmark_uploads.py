"""Deletes the 7 confirmed-benchmark/throwaway uploads (and everything that
belongs to them) from the live DB. Ground-truthed against the actual
database by scripts/list_benchmark_uploads.py + inspect_benchmark_uploads.py
+ list_benchmark_storage.py before this was written - not guessed.

classification_jobs/validation_jobs/answer_key_jobs/unified_ai_jobs all use
ON DELETE SET NULL on upload_id (deliberately, so a real job's history
survives an upload being deleted) - so deleting the Upload row alone would
NOT remove them, just orphan them from their upload. They are deleted
explicitly here instead. questions/options/extraction_jobs all use ON
DELETE CASCADE at the DB level (verified in migrations 0001/0002/0010), so
deleting the Upload row is sufficient for those.

ai_usage_events is deliberately left untouched - its own docstring documents
it as a financial record that must survive upload deletion (ON DELETE SET
NULL, by design). Not in scope here per that existing rule.

    python -m scripts.cleanup_benchmark_uploads
"""

import sys

from app.auth import models as auth_models  # noqa: F401
from app.core.db import SessionLocal
from app.questions.answer_key_models import AnswerKeyJob
from app.questions.classification_models import ClassificationJob
from app.questions.ingestion_models import ExtractionJob, Upload
from app.questions.models import Option, Question
from app.questions.unified_ai_models import UnifiedAIJob
from app.questions.validation_models import ValidationJob

BENCHMARK_UPLOAD_IDS = [
    "4a4fe204-3512-48d8-b62c-0b0fb5be0ff5",
    "23db3762-7822-4a00-9ae1-c2c2fbabde10",
    "9871be4b-1177-4b42-baa1-492eafca8e71",
    "24dbaa4c-7195-4846-bda7-c075ffbcb7ef",
    "7e73b8cf-d811-40f7-b36f-6a33348fa53c",
    "6da8d846-a3ac-4dd8-b035-81fdf812bd09",
    "74b72950-4d46-4637-b4f0-800d8999931e",
]


def main() -> int:
    db = SessionLocal()
    try:
        uploads = db.query(Upload).filter(Upload.id.in_(BENCHMARK_UPLOAD_IDS)).all()
        found_ids = {str(u.id) for u in uploads}
        missing = set(BENCHMARK_UPLOAD_IDS) - found_ids
        if missing:
            print(f"ABORT: expected uploads not found (already deleted or ID typo?): {missing}")
            return 1
        if len(uploads) != len(BENCHMARK_UPLOAD_IDS):
            print("ABORT: upload count mismatch, refusing to proceed blind.")
            return 1

        print("Deleting exactly these uploads:")
        for u in uploads:
            print(f"  {u.id}  {u.filename}")

        q_count = db.query(Question).filter(Question.upload_id.in_(BENCHMARK_UPLOAD_IDS)).count()
        opt_count = (
            db.query(Option)
            .join(Question, Option.question_id == Question.id)
            .filter(Question.upload_id.in_(BENCHMARK_UPLOAD_IDS))
            .count()
        )

        # Explicit deletes for the four SET-NULL-on-delete job tables - these
        # would NOT be removed by deleting the Upload row alone.
        cls_deleted = (
            db.query(ClassificationJob)
            .filter(ClassificationJob.upload_id.in_(BENCHMARK_UPLOAD_IDS))
            .delete(synchronize_session=False)
        )
        val_deleted = (
            db.query(ValidationJob)
            .filter(ValidationJob.upload_id.in_(BENCHMARK_UPLOAD_IDS))
            .delete(synchronize_session=False)
        )
        ak_deleted = (
            db.query(AnswerKeyJob)
            .filter(AnswerKeyJob.upload_id.in_(BENCHMARK_UPLOAD_IDS))
            .delete(synchronize_session=False)
        )
        uni_deleted = (
            db.query(UnifiedAIJob)
            .filter(UnifiedAIJob.upload_id.in_(BENCHMARK_UPLOAD_IDS))
            .delete(synchronize_session=False)
        )
        # extraction_jobs is ON DELETE CASCADE already, but count it now for
        # an accurate summary (it'll be gone once Upload is deleted below).
        ext_count = (
            db.query(ExtractionJob)
            .filter(ExtractionJob.upload_id.in_(BENCHMARK_UPLOAD_IDS))
            .count()
        )

        # Deleting Upload cascades questions -> options -> (extraction_jobs
        # separately) at the DB level (migrations 0001/0002/0010).
        upload_deleted = (
            db.query(Upload).filter(Upload.id.in_(BENCHMARK_UPLOAD_IDS)).delete(synchronize_session=False)
        )

        db.commit()

        print("\nDeleted:")
        print(f"  uploads:              {upload_deleted}")
        print(f"  questions (cascaded): {q_count}")
        print(f"  options (cascaded):   {opt_count}")
        print(f"  extraction_jobs (cascaded): {ext_count}")
        print(f"  classification_jobs:  {cls_deleted}")
        print(f"  validation_jobs:      {val_deleted}")
        print(f"  answer_key_jobs:      {ak_deleted}")
        print(f"  unified_ai_jobs:      {uni_deleted}")
        return 0
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
