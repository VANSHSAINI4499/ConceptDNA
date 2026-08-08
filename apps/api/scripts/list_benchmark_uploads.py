"""READ-ONLY. Lists every Upload row in the live DB with enough context to
tell a real production paper apart from a benchmark/throwaway one created by
scripts/benchmark_*.py or scripts/compare_unified_vs_legacy.py. Makes no
writes. Run before any cleanup script that actually deletes rows.

    python -m scripts.list_benchmark_uploads
"""

import re
import sys

from app.auth import models as auth_models  # noqa: F401 - registers Profile for Upload.uploaded_by's FK
from app.core.db import SessionLocal
from app.questions.answer_key_models import AnswerKeyJob
from app.questions.classification_models import ClassificationJob
from app.questions.ingestion_models import ExtractionJob, Upload
from app.questions.models import Option, Question
from app.questions.unified_ai_models import UnifiedAIJob
from app.questions.validation_models import ValidationJob

# Patterns actually used by the benchmark/comparison scripts to name their
# throwaway uploads (verified by reading each script, not guessed):
#   benchmark_classification_batching.py       -> "benchmark-classification-{label} (source: ...)"
#   benchmark_classification_batching_multi.py -> "benchmark-classification-multi-{label} (...)"
#   benchmark_report.py                        -> "benchmark-{label} (source: ...)"  e.g. "benchmark-after-crop-fix-..."
#   compare_unified_vs_legacy.py               -> "unified-comparison-throwaway (source: ...)"
BENCHMARK_PATTERN = re.compile(
    r"^(benchmark-|unified-comparison)", re.IGNORECASE
)
THROWAWAY_HINT = re.compile(r"throwaway|comparison", re.IGNORECASE)


def main() -> int:
    db = SessionLocal()
    try:
        uploads = db.query(Upload).order_by(Upload.created_at).all()
        print(f"{len(uploads)} upload(s) total in the database.\n")

        rows = []
        for u in uploads:
            q_count = db.query(Question).filter(Question.upload_id == u.id).count()
            opt_count = (
                db.query(Option)
                .join(Question, Option.question_id == Question.id)
                .filter(Question.upload_id == u.id)
                .count()
            )
            ext_jobs = db.query(ExtractionJob).filter(ExtractionJob.upload_id == u.id).count()
            cls_jobs = db.query(ClassificationJob).filter(ClassificationJob.upload_id == u.id).count()
            val_jobs = db.query(ValidationJob).filter(ValidationJob.upload_id == u.id).count()
            ak_jobs = db.query(AnswerKeyJob).filter(AnswerKeyJob.upload_id == u.id).count()
            uni_jobs = db.query(UnifiedAIJob).filter(UnifiedAIJob.upload_id == u.id).count()

            matched = bool(BENCHMARK_PATTERN.match(u.filename))
            hinted = bool(THROWAWAY_HINT.search(u.filename))
            classification = "BENCHMARK" if matched else ("REVIEW" if hinted else "KEEP")

            rows.append(
                dict(
                    id=str(u.id),
                    filename=u.filename,
                    status=u.status,
                    created_at=u.created_at,
                    questions=q_count,
                    options=opt_count,
                    extraction_jobs=ext_jobs,
                    classification_jobs=cls_jobs,
                    validation_jobs=val_jobs,
                    answer_key_jobs=ak_jobs,
                    unified_jobs=uni_jobs,
                    classification=classification,
                )
            )

        for r in rows:
            print(f"[{r['classification']}] {r['id']}")
            print(f"    filename:   {r['filename']}")
            print(f"    status:     {r['status']}   created_at: {r['created_at']}")
            print(
                f"    questions:  {r['questions']:<5} options: {r['options']:<5} "
                f"ext_jobs: {r['extraction_jobs']} cls_jobs: {r['classification_jobs']} "
                f"val_jobs: {r['validation_jobs']} ak_jobs: {r['answer_key_jobs']} uni_jobs: {r['unified_jobs']}"
            )
            print()

        benchmark = [r for r in rows if r["classification"] == "BENCHMARK"]
        review = [r for r in rows if r["classification"] == "REVIEW"]
        keep = [r for r in rows if r["classification"] == "KEEP"]

        print("=" * 70)
        print(f"BENCHMARK (matched known throwaway naming pattern): {len(benchmark)}")
        for r in benchmark:
            print(f"  {r['id']}  {r['filename']}")
        print(f"\nREVIEW (contains 'throwaway'/'comparison' but didn't match the exact prefix — needs a human look): {len(review)}")
        for r in review:
            print(f"  {r['id']}  {r['filename']}")
        print(f"\nKEEP (no benchmark signal found): {len(keep)}")
        for r in keep:
            print(f"  {r['id']}  {r['filename']}")

        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
