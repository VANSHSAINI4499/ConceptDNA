"""Run a validation job synchronously, in-process — no Celery/broker needed.
Same shape as scripts/run_classification_now.py / run_answer_key_now.py.

select_unvalidated (app/ai_pipeline/validation_service.py) already filters on
validation_confidence IS NULL, so scoping to an upload naturally processes
only its currently-unvalidated questions and leaves already-validated ones
untouched — no separate "only the new ones" flag needed.

    python -m scripts.run_validation_now --upload-id <uuid>
"""

import argparse
import sys
import uuid

from app.ai_pipeline.validation_service import run_validation_job
from app.core.db import SessionLocal
from app.questions.ingestion_models import Upload
from app.questions.validation_models import ValidationJob


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--upload-id", required=True)
    args = parser.parse_args()

    upload_id = uuid.UUID(args.upload_id)
    db = SessionLocal()
    try:
        if db.get(Upload, upload_id) is None:
            print(f"FAIL: no such upload {upload_id}")
            return 1

        job = ValidationJob(upload_id=upload_id, status="queued")
        db.add(job)
        db.commit()

        result = run_validation_job(db, job)
        print(result)
        return 0 if job.status == "succeeded" else 1
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
