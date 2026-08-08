"""Before/after benchmark report for the crop-assignment fix's effect on
the Unified AI Processing stage — reruns the SAME sample selection used by
scripts/compare_unified_vs_legacy.py against the (now crop-fixed) real
upload, and diffs the fresh result against the existing pre-fix throwaway
upload plus the real legacy baseline. Read-only against the real baseline;
creates one new throwaway upload for the fresh ("after") run, same pattern
as compare_unified_vs_legacy.py.

    python -m scripts.benchmark_report --upload-id <uuid> --before-upload-id <uuid> --limit 60 --per-bucket 3
"""

import argparse
import statistics
import sys
import uuid

from sqlalchemy.orm import selectinload

from app.auth import models as auth_models  # noqa: F401 - registers Profile for Upload.uploaded_by's FK
from app.ai_pipeline.unified_service import run_unified_job
from app.core.db import SessionLocal
from app.questions.ingestion_models import Upload
from app.questions.models import Option, Question
from app.questions.unified_ai_models import UnifiedAIJob
from scripts.compare_unified_vs_legacy import _pick_sample

# The 7 questions whose crop_source flipped embedded->full_page when the
# crop_provider.py size-sanity fix was applied (4 previously oversized/
# multi-question crops + 3 that lost their exact-count match as a side
# effect — see the conversation this script's commit is tied to).
CROP_AFFECTED_QUESTION_NUMBERS = {66, 69, 72, 125, 164, 171, 175}


def _snapshot(question: Question) -> dict:
    correct = next((o for o in question.options if o.is_correct), None)
    return {
        "subject": question.subject,
        "chapter": question.chapter,
        "topic": question.topic,
        "difficulty": question.difficulty,
        "answer": correct.content if correct else None,
        "confidence": question.confidence_score,
    }


def _run_fresh(db, source_upload: Upload, sample: list[Question], label: str) -> dict[int, dict]:
    """Copies `sample` into a new throwaway upload (with each question's
    CURRENT, i.e. crop-fixed, source_page_image_url), runs the unified
    stage, and returns {source_question_number: snapshot}."""
    throwaway = Upload(
        filename=f"benchmark-{label} (source: {source_upload.filename})",
        r2_key=source_upload.r2_key,
        file_size_bytes=source_upload.file_size_bytes,
        uploaded_by=source_upload.uploaded_by,
        status="extracted",
    )
    db.add(throwaway)
    db.flush()

    copy_id_to_number: dict[uuid.UUID, int] = {}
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
                    order_index=o.order_index, label=o.label, is_correct=False,
                )
            )
        copy_id_to_number[copy.id] = q.source_question_number
    db.commit()
    print(f"[{label}] throwaway upload {throwaway.id}, {len(sample)} questions")

    job = UnifiedAIJob(upload_id=throwaway.id, status="queued")
    db.add(job)
    db.commit()
    result = run_unified_job(db, job)
    print(f"[{label}] job result: {result}")

    copies = (
        db.query(Question)
        .options(selectinload(Question.options))
        .filter(Question.upload_id == throwaway.id)
        .all()
    )
    return {copy_id_to_number[c.id]: _snapshot(c) for c in copies}


def _load_existing(db, upload_id: uuid.UUID) -> dict[int, dict]:
    copies = (
        db.query(Question)
        .options(selectinload(Question.options))
        .filter(Question.upload_id == upload_id)
        .all()
    )
    return {c.source_question_number: _snapshot(c) for c in copies}


def _pct(n: int, total: int) -> str:
    return f"{n}/{total} ({100 * n / total:.0f}%)" if total else "n/a"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--upload-id", required=True, help="Real upload (crop-fixed) to draw the sample from")
    parser.add_argument("--before-upload-id", required=True, help="Existing pre-crop-fix throwaway upload")
    parser.add_argument("--limit", type=int, default=60)
    parser.add_argument("--per-bucket", type=int, default=3)
    args = parser.parse_args()

    source_upload_id = uuid.UUID(args.upload_id)
    before_upload_id = uuid.UUID(args.before_upload_id)
    db = SessionLocal()
    try:
        source_upload = db.get(Upload, source_upload_id)
        if source_upload is None:
            print(f"FAIL: no such upload {source_upload_id}")
            return 1

        # Same deterministic selection as the original run — subject/type
        # assignments are unchanged by the crop fix, so this reproduces the
        # identical 50-question sample.
        sample = _pick_sample(db, source_upload_id, args.limit, args.per_bucket)
        print(f"Sample: {len(sample)} question(s), numbers = "
              f"{sorted(q.source_question_number for q in sample)}\n")

        legacy = {q.source_question_number: _snapshot(q) for q in sample}
        before = _load_existing(db, before_upload_id)
        after = _run_fresh(db, source_upload, sample, "after-crop-fix")

        missing_before = [n for n in legacy if n not in before]
        missing_after = [n for n in legacy if n not in after]
        if missing_before or missing_after:
            print(f"\nWARNING: missing from before={missing_before}, missing from after={missing_after}")

        numbers = sorted(n for n in legacy if n in before and n in after)

        def _accuracy(field: str, run: dict[int, dict]) -> tuple[int, int]:
            n_match = sum(1 for n in numbers if run[n][field] == legacy[n][field])
            return n_match, len(numbers)

        print("\n" + "=" * 70)
        print("BEFORE vs AFTER crop fix — accuracy vs. legacy ground truth")
        print("=" * 70)
        for field in ("subject", "chapter", "topic", "answer"):
            b = _accuracy(field, before)
            a = _accuracy(field, after)
            print(f"{field.capitalize():<10} before: {_pct(*b):<14} after: {_pct(*a)}")

        def _conf_stats(run: dict[int, dict]) -> str:
            vals = [run[n]["confidence"] for n in numbers if run[n]["confidence"] is not None]
            if not vals:
                return "n/a"
            return (f"mean={statistics.mean(vals):.2f} median={statistics.median(vals):.2f} "
                    f"min={min(vals):.2f} max={max(vals):.2f} n={len(vals)}")

        print(f"\nConfidence  before: {_conf_stats(before)}")
        print(f"Confidence  after:  {_conf_stats(after)}")

        def _disagreements(run: dict[int, dict]) -> set[int]:
            return {n for n in numbers if run[n]["subject"] != legacy[n]["subject"]
                    or run[n]["answer"] != legacy[n]["answer"]}

        before_dis = _disagreements(before)
        after_dis = _disagreements(after)
        crop_affected_in_sample = {n for n in numbers if n in CROP_AFFECTED_QUESTION_NUMBERS}

        eliminated = before_dis - after_dis
        still_disagreeing = after_dis
        crop_related_eliminated = eliminated & crop_affected_in_sample
        crop_related_still_present = after_dis & crop_affected_in_sample
        genuine_remaining = after_dis - crop_affected_in_sample

        print(f"\nTotal disagreements (subject or answer mismatch vs legacy):")
        print(f"  before: {len(before_dis)}/{len(numbers)}  {sorted(before_dis)}")
        print(f"  after:  {len(after_dis)}/{len(numbers)}  {sorted(after_dis)}")
        print(f"\nCrop-affected questions in this sample: {sorted(crop_affected_in_sample)}")
        print(f"Crop-related disagreements ELIMINATED by the fix: {sorted(crop_related_eliminated)}")
        if crop_related_still_present:
            print(f"Crop-affected questions STILL disagreeing after the fix: {sorted(crop_related_still_present)}")
        print(f"\nRemaining GENUINE model disagreements (not crop-affected): "
              f"{len(genuine_remaining)}/{len(numbers) - len(crop_affected_in_sample)}")
        for n in sorted(genuine_remaining):
            print(f"  Q{n}: legacy answer={legacy[n]['answer']!r} vs after={after[n]['answer']!r} "
                  f"(subject legacy={legacy[n]['subject']!r} vs after={after[n]['subject']!r})")

        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
