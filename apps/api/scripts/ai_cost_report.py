"""AI Usage & Cost Report — read-only aggregation of real, measured Gemini
API usage recorded by app/ai_pipeline/gemini_router.py's generate_with_fallback
into the ai_usage_events table (every real call, success or failure).

Unlike extraction_quality_report.py / answer_key_quality_report.py (which
audit content quality), this reports spend: requests, tokens, images, and
estimated cost, broken down by stage and (optionally) by upload.

    python -m scripts.ai_cost_report
    python -m scripts.ai_cost_report --upload-id <uuid>
    python -m scripts.ai_cost_report --json
"""

import argparse
import json
import sys
import uuid
from collections import defaultdict

from app.ai_pipeline.usage_models import AiUsageEvent
from app.core.db import SessionLocal
from app.questions.ingestion_models import Upload


def build_report(db, upload_id: uuid.UUID | None) -> dict:
    query = db.query(AiUsageEvent)
    if upload_id is not None:
        query = query.filter(AiUsageEvent.upload_id == upload_id)
    events = query.all()

    by_stage: dict[str, list[AiUsageEvent]] = defaultdict(list)
    for e in events:
        by_stage[e.stage].append(e)

    stage_rows = []
    for stage in ("extraction", "classification", "answer_key", "validation"):
        rows = by_stage.get(stage, [])
        successes = [r for r in rows if r.success]
        by_model: dict[str, int] = defaultdict(int)
        for r in successes:
            by_model[r.model] += 1
        total_input = sum(r.input_tokens or 0 for r in successes)
        total_output = sum(r.output_tokens or 0 for r in successes)
        total_images = sum(r.images_sent for r in successes)
        total_cost = sum(float(r.estimated_cost_usd or 0) for r in successes)
        stage_rows.append(
            {
                "stage": stage,
                "total_calls": len(rows),
                "successful_calls": len(successes),
                "failed_calls": len(rows) - len(successes),
                "models_used": dict(by_model),
                "avg_input_tokens": round(total_input / len(successes), 1) if successes else None,
                "avg_output_tokens": round(total_output / len(successes), 1) if successes else None,
                "total_images": total_images,
                "estimated_cost_usd": round(total_cost, 6),
            }
        )

    all_successes = [r for r in events if r.success]
    total_input_tokens = sum(r.input_tokens or 0 for r in all_successes)
    total_output_tokens = sum(r.output_tokens or 0 for r in all_successes)
    total_cost = sum(float(r.estimated_cost_usd or 0) for r in all_successes)
    image_requests = sum(1 for r in all_successes if r.images_sent > 0)
    text_requests = sum(1 for r in all_successes if r.images_sent == 0)

    largest_contributor = max(stage_rows, key=lambda r: r["estimated_cost_usd"])["stage"] if stage_rows else None

    return {
        "scope": "all uploads" if upload_id is None else str(upload_id),
        "by_stage": stage_rows,
        "summary": {
            "total_requests": len(events),
            "total_successful_requests": len(all_successes),
            "total_failed_requests": len(events) - len(all_successes),
            "image_requests": image_requests,
            "text_only_requests": text_requests,
            "total_input_tokens": total_input_tokens,
            "total_output_tokens": total_output_tokens,
            "estimated_total_cost_usd": round(total_cost, 6),
            "largest_cost_contributor_stage": largest_contributor,
        },
    }


def _print_human(report: dict) -> None:
    print(f"=== AI Usage & Cost Report (real, measured — scope: {report['scope']}) ===\n")
    print(f"{'Stage':<15}{'Calls':<8}{'OK':<6}{'Fail':<6}{'AvgIn':<8}{'AvgOut':<8}{'Images':<8}{'Cost($)':<10}")
    for r in report["by_stage"]:
        print(
            f"{r['stage']:<15}{r['total_calls']:<8}{r['successful_calls']:<6}{r['failed_calls']:<6}"
            f"{str(r['avg_input_tokens'] or '-'):<8}{str(r['avg_output_tokens'] or '-'):<8}"
            f"{r['total_images']:<8}{r['estimated_cost_usd']:<10.6f}"
        )
        if r["models_used"]:
            print(f"  models: {r['models_used']}")
    print()
    s = report["summary"]
    print(f"Total requests           : {s['total_requests']}")
    print(f"  successful              : {s['total_successful_requests']}")
    print(f"  failed (quota/error)    : {s['total_failed_requests']}")
    print(f"Image requests            : {s['image_requests']}")
    print(f"Text-only requests        : {s['text_only_requests']}")
    print(f"Total input tokens        : {s['total_input_tokens']}")
    print(f"Total output tokens       : {s['total_output_tokens']}")
    print(f"Estimated total cost      : ${s['estimated_total_cost_usd']:.6f}")
    print(f"Largest cost contributor  : {s['largest_cost_contributor_stage']}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--upload-id", default=None)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    upload_id = uuid.UUID(args.upload_id) if args.upload_id else None

    db = SessionLocal()
    try:
        if upload_id is not None and db.get(Upload, upload_id) is None:
            print(f"FAIL: no such upload {upload_id}")
            return 1
        report = build_report(db, upload_id)
    finally:
        db.close()

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        _print_human(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
