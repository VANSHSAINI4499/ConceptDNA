"""Run a classification job synchronously, in-process — no Celery/broker
needed. Useful for a scoped catch-up run (e.g. after a targeted extraction
backfill) without spinning up a worker just for it.

select_unclassified (app/ai_pipeline/classification_service.py) already
filters on subject IS NULL, so scoping to an upload naturally processes only
its currently-unclassified questions and leaves already-classified ones
untouched — no separate "only the new ones" flag needed.

    python -m scripts.run_classification_now --upload-id <uuid>
"""

import argparse
import sys
import uuid

from app.ai_pipeline.classification_service import run_classification_job
from app.core.db import SessionLocal
from app.questions.classification_models import ClassificationJob
from app.questions.ingestion_models import Upload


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

        job = ClassificationJob(upload_id=upload_id, status="queued")
        db.add(job)
        db.commit()

        result = run_classification_job(db, job)
        print(result)
        return 0 if job.status == "succeeded" else 1
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
