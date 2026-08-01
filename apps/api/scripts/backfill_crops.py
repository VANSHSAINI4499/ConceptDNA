"""Backfill crop_source/source_page_image_url for already-extracted questions
using the embedded-image crop pipeline (app/ai_pipeline/crop_provider.py).

Pure PyMuPDF geometry — no Gemini call, deterministic, safe to re-run. Exists
because the crop pipeline was built and verified (dry-run + ad hoc page
checks) AFTER the real 141-question baseline was originally extracted, so
every one of those rows currently has crop_source=None (confirmed via
scripts/extraction_quality_report.py). Does not touch stem_text, options, or
any classification/validation field — only source_page_image_url and
extra["crop_source"].

    python -m scripts.backfill_crops --upload-id <uuid>
"""

import argparse
import sys
import uuid
from dataclasses import dataclass

from app.ai_pipeline import renderer
from app.ai_pipeline.crop_provider import assign_question_crops
from app.core import storage
from app.core.config import get_settings
from app.core.db import SessionLocal
from app.questions.ingestion_models import Upload
from app.questions.models import Question


@dataclass(frozen=True)
class _FigureAdapter:
    """Satisfies crop_provider's _FigureBearingQuestion Protocol from an
    already-persisted Question row (whose has_figure lives inside `extra`,
    not as its own column)."""

    has_figure: bool
    question_type: str


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--upload-id", required=True)
    args = parser.parse_args()

    upload_id = uuid.UUID(args.upload_id)
    settings = get_settings()
    db = SessionLocal()
    try:
        upload = db.get(Upload, upload_id)
        if upload is None:
            print(f"FAIL: no such upload {upload_id}")
            return 1

        pdf_bytes = storage.get_bytes(upload.r2_key)
        pages_by_number = {p.page_number: p for p in renderer.render_all(pdf_bytes, dpi=settings.render_dpi)}

        questions = db.query(Question).filter_by(upload_id=upload_id).all()
        by_page: dict[int, list[Question]] = {}
        for q in questions:
            if q.source_page_number is not None:
                by_page.setdefault(q.source_page_number, []).append(q)

        total_updated = 0
        for page_number, page_questions in sorted(by_page.items()):
            page_questions.sort(key=lambda q: q.source_question_number or 0)
            page = pages_by_number.get(page_number)
            if page is None:
                print(f"page {page_number}: SKIPPED — not found in rendered PDF")
                continue

            adapters = [
                _FigureAdapter(has_figure=bool((q.extra or {}).get("has_figure")), question_type=q.question_type)
                for q in page_questions
            ]
            crops = assign_question_crops(pdf_bytes, page_number, settings.question_crop_dpi, adapters, page.png_bytes)

            sources_seen = set()
            for q, (crop_bytes, crop_source) in zip(page_questions, crops):
                crop_key = storage.question_crop_key(str(upload_id), page_number, q.source_question_number)
                storage.put_bytes(crop_key, crop_bytes, "image/png")
                q.source_page_image_url = crop_key
                extra = dict(q.extra or {})
                extra["crop_source"] = crop_source
                q.extra = extra
                sources_seen.add(crop_source)
                total_updated += 1

            db.commit()
            print(f"page {page_number}: updated {len(page_questions)} question(s), sources={sorted(sources_seen)}")

        print(f"\nTotal questions updated: {total_updated}")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
