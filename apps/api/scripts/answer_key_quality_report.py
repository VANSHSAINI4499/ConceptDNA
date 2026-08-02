"""AI Answer Key Quality Report — read-only audit of one upload's answer-key
generation coverage and confidence distribution.

    python -m scripts.answer_key_quality_report --upload-id <uuid>
    python -m scripts.answer_key_quality_report --upload-id <uuid> --json
"""

import argparse
import json
import sys
import uuid

from app.ai_pipeline.confidence import REVIEW_PRIORITY_THRESHOLD
from app.core.db import SessionLocal
from app.questions.answer_key_models import AnswerKeyJob
from app.questions.ingestion_models import Upload
from app.questions.models import Question

HIGH_THRESHOLD = REVIEW_PRIORITY_THRESHOLD  # 0.85 — same bar the review queue itself gates on.
MEDIUM_THRESHOLD = 0.5


def _confidence_bucket(score: float) -> str:
    if score >= HIGH_THRESHOLD:
        return "high"
    if score >= MEDIUM_THRESHOLD:
        return "medium"
    return "low"


def build_report(db, upload_id: uuid.UUID) -> dict:
    upload = db.get(Upload, upload_id)
    if upload is None:
        raise ValueError(f"No such upload: {upload_id}")

    all_questions = db.query(Question).filter_by(upload_id=upload_id).all()
    total_questions = len(all_questions)
    answered = [q for q in all_questions if q.answer_key_confidence is not None]
    unanswered = total_questions - len(answered)

    buckets = {"high": 0, "medium": 0, "low": 0}
    model_usage: dict[str, int] = {}
    ambiguous_count = 0
    needs_review: list[dict] = []
    confidences: list[float] = []

    for q in answered:
        score = q.answer_key_confidence
        confidences.append(score)
        buckets[_confidence_bucket(score)] += 1

        answer_key = (q.extra or {}).get("answer_key", {})
        model = answer_key.get("model", "(unknown)")
        model_usage[model] = model_usage.get(model, 0) + 1

        if answer_key.get("is_ambiguous"):
            ambiguous_count += 1

        if score < HIGH_THRESHOLD:
            needs_review.append(
                {
                    "question_number": q.source_question_number,
                    "confidence": score,
                    "is_ambiguous": answer_key.get("is_ambiguous", False),
                    "reasons": answer_key.get("confidence_reasons", []),
                }
            )
    needs_review.sort(key=lambda r: r["confidence"])

    average_confidence = round(sum(confidences) / len(confidences), 3) if confidences else None

    # Job history for this upload — every AnswerKeyJob row that ever ran
    # against it, including any that were interrupted/failed, so a report
    # never silently omits a run just because it didn't finish cleanly.
    jobs = db.query(AnswerKeyJob).filter_by(upload_id=upload_id).order_by(AnswerKeyJob.created_at).all()
    job_history = [
        {
            "job_id": str(j.id),
            "status": j.status,
            "questions_total": j.questions_total,
            "questions_done": j.questions_done,
            "questions_retried": j.questions_retried,
            "questions_failed": j.questions_failed,
            "failed_questions": j.failed_questions,
            "error_message": j.error_message,
            "created_at": j.created_at.isoformat() if j.created_at else None,
            "finished_at": j.finished_at.isoformat() if j.finished_at else None,
        }
        for j in jobs
    ]
    total_retries = sum(j.questions_retried for j in jobs)
    all_failed_questions = [fq for j in jobs for fq in (j.failed_questions or [])]

    return {
        "upload_id": str(upload_id),
        "filename": upload.filename,
        "total_questions": total_questions,
        "total_processed": len(answered),
        "total_unprocessed": unanswered,
        "average_confidence": average_confidence,
        "confidence_distribution": {
            "high": buckets["high"],
            "medium": buckets["medium"],
            "low": buckets["low"],
        },
        "confidence_thresholds": {"high": f">= {HIGH_THRESHOLD}", "medium": f">= {MEDIUM_THRESHOLD}", "low": f"< {MEDIUM_THRESHOLD}"},
        "ambiguous_count": ambiguous_count,
        "questions_requiring_manual_review": needs_review,
        "questions_requiring_manual_review_count": len(needs_review),
        "model_usage": model_usage,
        "total_retries_across_all_jobs": total_retries,
        "failed_questions_across_all_jobs": all_failed_questions,
        "job_history": job_history,
    }


def _print_human(report: dict) -> None:
    print(f"=== AI Answer Key Quality Report: {report['filename']} ===\n")
    print(f"Total questions in upload : {report['total_questions']}")
    print(f"Total processed           : {report['total_processed']}")
    print(f"Total unprocessed         : {report['total_unprocessed']}")
    print(f"Average confidence        : {report['average_confidence']}")
    print()
    print("Confidence distribution:")
    dist = report["confidence_distribution"]
    thr = report["confidence_thresholds"]
    print(f"  High   ({thr['high']})  : {dist['high']}")
    print(f"  Medium ({thr['medium']}): {dist['medium']}")
    print(f"  Low    ({thr['low']})   : {dist['low']}")
    print()
    print(f"Ambiguous (model self-flagged): {report['ambiguous_count']}")
    print()
    print(f"Questions requiring manual review (<{report['confidence_thresholds']['high']}): "
          f"{report['questions_requiring_manual_review_count']}")
    for r in report["questions_requiring_manual_review"]:
        reasons = "; ".join(r["reasons"]) if r["reasons"] else ""
        print(f"  Q{r['question_number']}: confidence={r['confidence']:.2f} "
              f"ambiguous={r['is_ambiguous']} {reasons}")
    print()
    print("Model usage:")
    for model, count in sorted(report["model_usage"].items(), key=lambda kv: -kv[1]):
        print(f"  {model}: {count}")
    print()
    print(f"Total retries across all job runs: {report['total_retries_across_all_jobs']}")
    print(f"Total failed questions across all job runs: {len(report['failed_questions_across_all_jobs'])}")
    for fq in report["failed_questions_across_all_jobs"]:
        print(f"  question_id={fq.get('question_id')}: {fq.get('error')} (attempts={fq.get('attempts')})")
    print()
    print(f"Job history ({len(report['job_history'])} run(s) against this upload):")
    for j in report["job_history"]:
        print(f"  job {j['job_id']}: status={j['status']} "
              f"{j['questions_done']}/{j['questions_total']} done, "
              f"{j['questions_retried']} retried, {j['questions_failed']} failed")
        if j["error_message"]:
            print(f"    note: {j['error_message']}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--upload-id", required=True)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    db = SessionLocal()
    try:
        report = build_report(db, uuid.UUID(args.upload_id))
    finally:
        db.close()

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        _print_human(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
