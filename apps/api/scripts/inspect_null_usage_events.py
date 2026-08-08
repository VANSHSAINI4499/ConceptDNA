"""READ-ONLY. After the benchmark uploads were deleted, their
ai_usage_events rows had upload_id SET NULL by the FK (by design). Before
deleting any of them, check whether NULL-upload_id rows can be safely
isolated as "belonged to the 7 deleted benchmark uploads" vs. genuine
system-wide (upload_id was always NULL) events, using created_at.
"""

import sys

from app.ai_pipeline.usage_models import AiUsageEvent
from app.core.db import SessionLocal

# created_at range covering when the 7 benchmark uploads existed (first
# created 2026-08-04 12:07:21 UTC, deleted just now).
BENCHMARK_WINDOW_START = "2026-08-04 12:00:00"


def main() -> int:
    db = SessionLocal()
    try:
        total = db.query(AiUsageEvent).count()
        null_upload = db.query(AiUsageEvent).filter(AiUsageEvent.upload_id.is_(None)).count()
        not_null_upload = total - null_upload

        print(f"Total ai_usage_events: {total}")
        print(f"  upload_id IS NULL:     {null_upload}")
        print(f"  upload_id IS NOT NULL: {not_null_upload}")

        # Distribution of NULL-upload_id rows by date, to see if they cluster
        # tightly around the benchmark window or are spread across the whole
        # project history (implying real system-wide events mixed in).
        rows = (
            db.query(AiUsageEvent.created_at, AiUsageEvent.stage)
            .filter(AiUsageEvent.upload_id.is_(None))
            .order_by(AiUsageEvent.created_at)
            .all()
        )
        by_day: dict[str, int] = {}
        by_stage: dict[str, int] = {}
        for created_at, stage in rows:
            day = created_at.strftime("%Y-%m-%d")
            by_day[day] = by_day.get(day, 0) + 1
            by_stage[stage] = by_stage.get(stage, 0) + 1

        print("\nNULL-upload_id rows by day:")
        for day, count in sorted(by_day.items()):
            print(f"  {day}: {count}")

        print("\nNULL-upload_id rows by stage:")
        for stage, count in sorted(by_stage.items()):
            print(f"  {stage}: {count}")

        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
