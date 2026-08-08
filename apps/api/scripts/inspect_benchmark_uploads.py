"""READ-ONLY. For the 7 uploads identified as BENCHMARK by
scripts/list_benchmark_uploads.py: checks question approval status (must
never delete approved content) and counts ai_usage_events rows that
reference them (financial records - see AiUsageEvent's docstring).

    python -m scripts.inspect_benchmark_uploads
"""

import sys

from app.auth import models as auth_models  # noqa: F401
from app.ai_pipeline.usage_models import AiUsageEvent
from app.core.db import SessionLocal
from app.questions.models import Question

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
        any_approved = False
        for uid in BENCHMARK_UPLOAD_IDS:
            statuses = (
                db.query(Question.status, Question.id)
                .filter(Question.upload_id == uid)
                .all()
            )
            counts: dict[str, int] = {}
            for status, _ in statuses:
                counts[status] = counts.get(status, 0) + 1
            approved = counts.get("approved", 0)
            if approved:
                any_approved = True
            usage_count = db.query(AiUsageEvent).filter(AiUsageEvent.upload_id == uid).count()
            print(f"{uid}: {counts}  ai_usage_events={usage_count}")

        print()
        print("ANY APPROVED QUESTIONS FOUND:", any_approved)
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
