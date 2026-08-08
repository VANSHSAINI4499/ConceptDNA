"""Audit every upload for the stale-extraction-job pattern and repair it.

The bug this repairs: an upload can have every question fully extracted
(build_report finds zero missing question numbers, zero zero-yield pages)
while its latest ExtractionJob row still says status="failed" — because
whatever recovered the missing questions (scripts/backfill_missing_pages.py,
historically, before it called reconcile_completed_extraction_job itself;
or any other one-off recovery) persisted the questions but never reconciled
the job row. See app/core/jobs.py:reconcile_completed_extraction_job for the
shared fix, now also called automatically from GET /admin/uploads/{id} and
from extract_upload's own crash handler — this script is for the *existing*
rows created before that existed, and doubles as a periodic/manual audit.

Never overwrites or deletes anything — only ever inserts a new succeeded
ExtractionJob row, exactly like the automatic call sites. Safe to re-run: a
no-op for any upload that's already consistent.

    python -m scripts.repair_stale_extraction_jobs           # audit + repair all uploads
    python -m scripts.repair_stale_extraction_jobs --dry-run  # report only, no writes
"""

import argparse
import sys

from app.ai_pipeline.quality_report import build_report
from app.core.db import SessionLocal
from app.core.jobs import reconcile_completed_extraction_job
from app.questions.ingestion_models import ExtractionJob, Upload


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="Report only — no writes.")
    args = parser.parse_args()

    db = SessionLocal()
    try:
        uploads = db.query(Upload).order_by(Upload.created_at).all()
        stale_found = 0
        repaired = 0

        for upload in uploads:
            latest = (
                db.query(ExtractionJob)
                .filter(ExtractionJob.upload_id == upload.id)
                .order_by(ExtractionJob.created_at.desc())
                .first()
            )
            if latest is None or latest.status in ("succeeded", "queued", "running"):
                print(f"OK        {upload.filename[:55]:57s} latest={latest.status if latest else 'none'}")
                continue

            report = build_report(db, upload.id)
            is_complete = not report["missing_question_numbers"] and not report["pages_with_extraction_failures"]
            if not is_complete:
                print(
                    f"REAL FAIL {upload.filename[:55]:57s} latest={latest.status} — "
                    f"genuinely incomplete ({len(report['missing_question_numbers'])} missing question(s), "
                    f"{len(report['pages_with_extraction_failures'])} zero-yield page(s)); left as-is"
                )
                continue

            stale_found += 1
            if args.dry_run:
                print(
                    f"STALE     {upload.filename[:55]:57s} latest={latest.status} but "
                    f"{report['extracted_question_count']}/{report['expected_question_count']} questions present, "
                    f"0 missing — would reconcile (dry-run, no write)"
                )
                continue

            reconciled = reconcile_completed_extraction_job(db, upload.id)
            if reconciled is not None:
                repaired += 1
                print(
                    f"REPAIRED  {upload.filename[:55]:57s} inserted ExtractionJob {reconciled.id} "
                    f"(succeeded, {reconciled.questions_extracted} questions) — original {latest.status} "
                    f"row {latest.id} left untouched"
                )
            else:
                # Shouldn't happen given the is_complete check just above, but
                # report it plainly rather than silently disagreeing with itself.
                print(f"?         {upload.filename[:55]:57s} was stale but reconcile returned None — investigate")

        print(f"\n{len(uploads)} upload(s) audited, {stale_found} stale, {repaired} repaired.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
