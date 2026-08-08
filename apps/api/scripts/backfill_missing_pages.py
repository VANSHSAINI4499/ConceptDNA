"""Re-extract specific pages of an already-processed upload and persist the
new questions, without touching any other page's already-extracted/already-
classified rows.

For the real baseline (upload e790b4be-...), the Extraction Quality Report
audit found exactly 4 pages (3, 13, 14, 17) that returned a validly-parsed
but empty result during the original run — a flaky/transient Gemini response,
not a content problem (3 of 4 succeeded on the very next attempt during that
audit). This script re-runs just those pages through the now-hardened
_extract_one_page (ExtractionQualityError + retry, see workers/tasks.py),
which is exactly the fix for that failure mode.

Refuses to touch a page that already has persisted questions — this is a
"fill in what's missing" tool, not a "replace what's there" tool (that's
the suspicious-page pass inside extract_upload itself, which runs
automatically during a real job).

    python -m scripts.backfill_missing_pages --upload-id <uuid> --pages 3,13,14,17
"""

import argparse
import sys
import uuid

from app.ai_pipeline import renderer
from app.ai_pipeline.extractor import read_declared_topics
from app.core import storage
from app.core.config import get_settings
from app.core.db import SessionLocal
from app.core.jobs import reconcile_completed_extraction_job
from app.core.parallel import run_concurrent
from app.questions.ingestion_models import Upload
from app.questions.models import Question
from workers.tasks import PAGE_MAX_RETRIES, _extract_one_page, _persist_page_result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--upload-id", required=True)
    parser.add_argument("--pages", required=True, help="Comma-separated page numbers, e.g. 3,13,14,17")
    args = parser.parse_args()

    upload_id = uuid.UUID(args.upload_id)
    page_numbers = [int(p) for p in args.pages.split(",")]

    settings = get_settings()
    db = SessionLocal()
    try:
        upload = db.get(Upload, upload_id)
        if upload is None:
            print(f"FAIL: no such upload {upload_id}")
            return 1

        already_populated = [
            p for p in page_numbers
            if db.query(Question.id).filter_by(upload_id=upload_id, source_page_number=p).first() is not None
        ]
        if already_populated:
            print(f"FAIL: page(s) {already_populated} already have persisted questions — "
                  "this script only fills in genuinely missing pages. Use the suspicious-page "
                  "pass (runs automatically inside extract_upload) to replace an existing page.")
            return 1

        pdf_bytes = storage.get_bytes(upload.r2_key)
        rendered_by_number = {p.page_number: p for p in renderer.render_all(pdf_bytes, dpi=settings.render_dpi)}
        missing_render = [p for p in page_numbers if p not in rendered_by_number]
        if missing_render:
            print(f"FAIL: page(s) {missing_render} don't exist in the rendered PDF (page_count={upload.page_count})")
            return 1

        declared_topics = read_declared_topics(renderer.extract_text_layer(pdf_bytes, 1))
        pages = [rendered_by_number[p] for p in page_numbers]

        total_persisted = 0
        failed: list[int] = []
        for r in run_concurrent(
            pages,
            lambda page: _extract_one_page(page, str(upload_id), declared_topics),
            max_workers=settings.ai_pipeline_max_workers,
            max_retries=PAGE_MAX_RETRIES,
        ):
            page = r.item
            if r.ok:
                extraction = r.result["extraction"]
                model_used = r.result["model_used"]
                try:
                    # Same isolation as extract_upload (workers/tasks.py): a
                    # page's extraction can succeed while persisting its
                    # crops hits a transient storage error that outlasts
                    # storage.py's own 3-attempt retry. Without this, one
                    # page's storage hiccup crashes the whole backfill run
                    # and discards every other page's already-computed work.
                    count = _persist_page_result(db, str(upload_id), pdf_bytes, page, extraction, model_used, settings)
                    db.commit()
                    total_persisted += count
                    print(f"page {page.page_number}: persisted {count} question(s) via {model_used} "
                          f"({r.attempts} attempt(s))")
                except Exception as exc:
                    db.rollback()
                    failed.append(page.page_number)
                    print(f"page {page.page_number}: extracted but FAILED to persist: {exc}")
            else:
                failed.append(page.page_number)
                print(f"page {page.page_number}: FAILED after {r.attempts} attempt(s): {r.error}")

        # If this backfill brought the upload to a genuinely complete state
        # (build_report finds zero missing questions, zero zero-yield
        # pages), insert a proper succeeded ExtractionJob row — see
        # app/core/jobs.py. Never touches/overwrites the original failed
        # row(s); those stay as accurate history of what actually happened.
        total_questions = db.query(Question).filter_by(upload_id=upload_id).count()
        reconciled = reconcile_completed_extraction_job(db, upload_id, pdf_bytes=pdf_bytes)
        if reconciled is not None:
            print(f"Reconciled: inserted succeeded ExtractionJob {reconciled.id} "
                  f"({reconciled.questions_extracted} questions, job history preserved).")
        else:
            print("Not yet fully complete (or already reconciled) — latest ExtractionJob left as-is.")

        print(f"\nTotal persisted this run: {total_persisted}. Upload now has {total_questions} question(s).")
        if failed:
            print(f"Still failing: {failed}")
            return 1
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
