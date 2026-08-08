"""Run an answer-key generation job synchronously, in-process — no Celery/
broker needed. Same shape as scripts/run_classification_now.py.

select_unanswered (app/ai_pipeline/answer_key_service.py) already filters on
answer_key_confidence IS NULL, so scoping to an upload naturally processes
only its currently-unanswered questions and leaves already-answered ones
untouched — no separate "only the new ones" flag needed.

    python -m scripts.run_answer_key_now --upload-id <uuid>
"""

import argparse
import sys
import uuid

from app.ai_pipeline.answer_key_service import run_answer_key_job
from app.core.db import SessionLocal
from app.questions.answer_key_models import AnswerKeyJob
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

        job = AnswerKeyJob(upload_id=upload_id, status="queued")
        db.add(job)
        db.commit()

        result = run_answer_key_job(db, job)
        print(result)
        return 0 if job.status == "succeeded" else 1
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
