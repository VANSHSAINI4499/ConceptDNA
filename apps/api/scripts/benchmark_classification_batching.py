"""Benchmark classification batching (settings.classification_batch_size)
against today's unbatched path, on the same real sample, same methodology
as scripts/compare_unified_vs_legacy.py — copy real questions into a
throwaway upload, run both paths against separate copies, diff against the
real (already-classified) source rows, and report accuracy + real
API-call/token/latency/cost numbers pulled from ai_usage_events.

Never touches the real baseline. Two new throwaway uploads are created
(one per path) and left in the DB for inspection.

    python -m scripts.benchmark_classification_batching --upload-id <uuid> --limit 30 --batch-size 5
"""

import argparse
import sys
import uuid

from sqlalchemy import func
from sqlalchemy.orm import selectinload

from app.ai_pipeline.classification_service import run_classification_job
from app.ai_pipeline.usage_models import AiUsageEvent
from app.auth import models as auth_models  # noqa: F401 - registers Profile for Upload.uploaded_by's FK
from app.core.config import get_settings
from app.core.db import SessionLocal
from app.questions.classification_models import ClassificationJob
from app.questions.ingestion_models import Upload
from app.questions.models import Option, Question


def _pick_sample(db, upload_id: uuid.UUID, limit: int) -> list[Question]:
    """Real, already-classified questions, most recent extraction order —
    reused as ground truth to compare each path's fresh classification
    against."""
    return (
        db.query(Question)
        .options(selectinload(Question.options))
        .filter(Question.upload_id == upload_id, Question.subject.isnot(None))
        .order_by(Question.source_question_number)
        .limit(limit)
        .all()
    )


def _copy_into_throwaway(db, source_upload: Upload, sample: list[Question], label: str) -> Upload:
    throwaway = Upload(
        filename=f"benchmark-classification-{label} (source: {source_upload.filename})",
        r2_key=source_upload.r2_key,
        file_size_bytes=source_upload.file_size_bytes,
        uploaded_by=source_upload.uploaded_by,
        status="extracted",
    )
    db.add(throwaway)
    db.flush()
    for q in sample:
        copy = Question(
            question_type=q.question_type,
            stem_text=q.stem_text,
            source_page_image_url=q.source_page_image_url,
            upload_id=throwaway.id,
            source_page_number=q.source_page_number,
            source_question_number=q.source_question_number,
            extraction_model=q.extraction_model,
            extraction_confidence=q.extraction_confidence,
        )
        db.add(copy)
        db.flush()
        for o in q.options:
            db.add(
                Option(
                    question_id=copy.id, option_type=o.option_type, content=o.content,
                    order_index=o.order_index, label=o.label, is_correct=o.is_correct,
                )
            )
    db.commit()
    return throwaway


def _usage_stats(db, stage: str, upload_id: uuid.UUID) -> dict:
    row = (
        db.query(
            func.count().label("n"),
            func.avg(AiUsageEvent.input_tokens).label("avg_in"),
            func.avg(AiUsageEvent.output_tokens).label("avg_out"),
            func.avg(AiUsageEvent.response_time_ms).label("avg_ms"),
            func.sum(AiUsageEvent.estimated_cost_usd).label("total_cost"),
        )
        .filter(AiUsageEvent.stage == stage, AiUsageEvent.upload_id == upload_id, AiUsageEvent.success.is_(True))
        .one()
    )
    return {
        "successful_calls": row.n or 0,
        "avg_input_tokens": float(row.avg_in) if row.avg_in else None,
        "avg_output_tokens": float(row.avg_out) if row.avg_out else None,
        "avg_latency_ms": float(row.avg_ms) if row.avg_ms else None,
        "total_cost_usd": float(row.total_cost) if row.total_cost else 0.0,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--upload-id", required=True)
    parser.add_argument("--limit", type=int, default=30)
    parser.add_argument("--batch-size", type=int, default=5)
    args = parser.parse_args()

    source_upload_id = uuid.UUID(args.upload_id)
    db = SessionLocal()
    try:
        source_upload = db.get(Upload, source_upload_id)
        if source_upload is None:
            print(f"FAIL: no such upload {source_upload_id}")
            return 1

        sample = _pick_sample(db, source_upload_id, args.limit)
        print(f"Sample: {len(sample)} question(s), numbers = "
              f"{sorted(q.source_question_number for q in sample)}\n")

        legacy = {
            q.source_question_number: {
                "subject": q.subject, "chapter": q.chapter, "topic": q.topic, "difficulty": q.difficulty,
            }
            for q in sample
        }

        results = {}
        for label, batch_size in (("unbatched", 1), (f"batched-{args.batch_size}", args.batch_size)):
            settings = get_settings()
            original = settings.classification_batch_size
            settings.classification_batch_size = batch_size
            try:
                throwaway = _copy_into_throwaway(db, source_upload, sample, label)
                job = ClassificationJob(upload_id=throwaway.id, status="queued")
                db.add(job)
                db.commit()
                job_result = run_classification_job(db, job)
                print(f"[{label}] job result: {job_result}")

                stage = "classification_batch" if batch_size > 1 else "classification"
                usage = _usage_stats(db, stage, throwaway.id)
                print(f"[{label}] usage: {usage}\n")

                copies = (
                    db.query(Question)
                    .filter(Question.upload_id == throwaway.id)
                    .all()
                )
                by_number = {c.source_question_number: c for c in copies}
                results[label] = {"job": job_result, "usage": usage, "by_number": by_number,
                                   "upload_id": str(throwaway.id)}
            finally:
                settings.classification_batch_size = original

        print("=" * 70)
        print("ACCURACY vs. real legacy classification")
        print("=" * 70)
        numbers = sorted(legacy.keys())
        for label, data in results.items():
            by_number = data["by_number"]
            subject_ok = sum(1 for n in numbers if n in by_number and by_number[n].subject == legacy[n]["subject"])
            chapter_ok = sum(1 for n in numbers if n in by_number and by_number[n].chapter == legacy[n]["chapter"])
            topic_ok = sum(1 for n in numbers if n in by_number and by_number[n].topic == legacy[n]["topic"])
            n = len(numbers)
            print(f"[{label}] subject: {subject_ok}/{n} ({100*subject_ok/n:.0f}%)  "
                  f"chapter: {chapter_ok}/{n} ({100*chapter_ok/n:.0f}%)  "
                  f"topic: {topic_ok}/{n} ({100*topic_ok/n:.0f}%)")

        print("\n" + "=" * 70)
        print("COST / LATENCY / CALLS (real, measured)")
        print("=" * 70)
        for label, data in results.items():
            u = data["usage"]
            j = data["job"]
            print(f"[{label}] {u['successful_calls']} successful call(s) for {j['questions_done']} question(s) "
                  f"({j['questions_done']/max(u['successful_calls'],1):.1f} questions/call)")
            print(f"          avg input={u['avg_input_tokens']:.0f}tok  output={u['avg_output_tokens']:.0f}tok  "
                  f"latency={u['avg_latency_ms']:.0f}ms  total_cost=${u['total_cost_usd']:.5f}")

        print(f"\nThrowaway uploads: " + ", ".join(f"{label}={d['upload_id']}" for label, d in results.items()))
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
