"""READ-ONLY. Post-cleanup integrity check: no orphaned questions/options/
jobs, no orphaned storage folders, and the upload list is back down to only
genuine production papers.

    python -m scripts.verify_cleanup_integrity
"""

import sys

from app.auth import models as auth_models  # noqa: F401
from app.core.db import SessionLocal
from app.core.storage import _bucket
from app.questions.answer_key_models import AnswerKeyJob
from app.questions.classification_models import ClassificationJob
from app.questions.ingestion_models import ExtractionJob, Upload
from app.questions.models import Option, Question
from app.questions.unified_ai_models import UnifiedAIJob
from app.questions.validation_models import ValidationJob


def _walk(bucket, prefix: str) -> list[str]:
    keys = []
    for entry in bucket.list(path=prefix):
        name = entry.get("name")
        full = f"{prefix}/{name}" if prefix else name
        if entry.get("id") is None:
            keys.extend(_walk(bucket, full))
        else:
            keys.append(full)
    return keys


def main() -> int:
    db = SessionLocal()
    ok = True
    try:
        upload_ids = {str(u.id) for u in db.query(Upload.id).all()}

        orphan_questions = (
            db.query(Question)
            .filter(Question.upload_id.isnot(None))
            .filter(~Question.upload_id.in_(db.query(Upload.id)))
            .count()
        )
        orphan_options = (
            db.query(Option)
            .outerjoin(Question, Option.question_id == Question.id)
            .filter(Question.id.is_(None))
            .count()
        )
        orphan_ext = (
            db.query(ExtractionJob)
            .filter(~ExtractionJob.upload_id.in_(db.query(Upload.id)))
            .count()
        )

        def orphan_job(model):
            return (
                db.query(model)
                .filter(model.upload_id.isnot(None))
                .filter(~model.upload_id.in_(db.query(Upload.id)))
                .count()
            )

        orphan_cls = orphan_job(ClassificationJob)
        orphan_val = orphan_job(ValidationJob)
        orphan_ak = orphan_job(AnswerKeyJob)
        orphan_uni = orphan_job(UnifiedAIJob)

        print("Orphan checks (should all be 0):")
        print(f"  questions with dangling upload_id:        {orphan_questions}")
        print(f"  options with no parent question:          {orphan_options}")
        print(f"  extraction_jobs with dangling upload_id:  {orphan_ext}")
        print(f"  classification_jobs with dangling upload_id: {orphan_cls}")
        print(f"  validation_jobs with dangling upload_id:     {orphan_val}")
        print(f"  answer_key_jobs with dangling upload_id:     {orphan_ak}")
        print(f"  unified_ai_jobs with dangling upload_id:     {orphan_uni}")

        if any([orphan_questions, orphan_options, orphan_ext, orphan_cls, orphan_val, orphan_ak, orphan_uni]):
            ok = False

        # Storage: every uploads/{id}/... folder must correspond to a real Upload row.
        bucket = _bucket()
        top_level = [e["name"] for e in bucket.list(path="uploads") if e.get("id") is None]
        orphan_folders = [name for name in top_level if name not in upload_ids]
        print(f"\n  storage folders under uploads/ with no matching Upload row: {len(orphan_folders)}")
        if orphan_folders:
            ok = False
            for f in orphan_folders:
                print(f"    orphan folder: uploads/{f}")

        remaining = db.query(Upload).order_by(Upload.created_at).all()
        print(f"\nRemaining uploads ({len(remaining)}):")
        for u in remaining:
            print(f"  {u.id}  {u.filename}")

        benchmark_like = [
            u for u in remaining
            if u.filename.lower().startswith(("benchmark-", "unified-comparison"))
        ]
        if benchmark_like:
            ok = False
            print(f"\n  WARNING: {len(benchmark_like)} remaining upload(s) still look benchmark-named!")

        print(f"\nDATABASE INTEGRITY CHECK: {'PASSED' if ok else 'FAILED'}")
        return 0 if ok else 1
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
