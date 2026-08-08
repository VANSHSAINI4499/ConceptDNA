"""Run a Unified AI Processing job synchronously, in-process — no Celery/
broker needed. Same shape as scripts/run_classification_now.py /
run_answer_key_now.py.

select_unprocessed (app/ai_pipeline/unified_service.py) already filters on
subject IS NULL, so scoping to an upload naturally processes only its
currently-unprocessed questions and leaves already-processed ones untouched
— no separate "only the new ones" flag needed.

    python -m scripts.run_unified_now --upload-id <uuid>
"""

import argparse
import sys
import uuid

from app.ai_pipeline.unified_service import run_unified_job
from app.core.db import SessionLocal
from app.questions.ingestion_models import Upload
from app.questions.unified_ai_models import UnifiedAIJob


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

        job = UnifiedAIJob(upload_id=upload_id, status="queued")
        db.add(job)
        db.commit()

        result = run_unified_job(db, job)
        print(result)
        return 0 if job.status == "succeeded" else 1
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
