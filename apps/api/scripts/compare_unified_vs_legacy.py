"""Phase 1 verification for the Unified AI Processing stage (see the
approved plan for the merge of classification+answer-key+validation into
one call). Never touches the real baseline: copies a representative sample
of already-processed real questions into a brand-new throwaway Upload
(re-pointing at the SAME real crop images — read-only, safe), runs the new
unified stage against the copies only, and diffs the result against the
source questions' known-good legacy output.

    python -m scripts.compare_unified_vs_legacy --upload-id <uuid> --limit 25
"""

import argparse
import sys
import uuid

from sqlalchemy.orm import selectinload

from app.auth import models as auth_models  # noqa: F401 - registers Profile for Upload.uploaded_by's FK
from app.ai_pipeline.unified_service import run_unified_job
from app.core.db import SessionLocal
from app.questions.ingestion_models import Upload
from app.questions.models import Option, Question
from app.questions.unified_ai_models import UnifiedAIJob


def _pick_sample(db, upload_id: uuid.UUID, limit: int, per_bucket: int) -> list[Question]:
    """Up to `per_bucket` questions per (subject, question_type) combination
    actually present, up to `limit` total — maximizes real variety instead
    of just taking the first N (which would skew toward one subject's early
    pages), while still getting more than one data point per combination."""
    all_q = (
        db.query(Question)
        .options(selectinload(Question.options))
        .filter(Question.upload_id == upload_id, Question.subject.isnot(None))
        .order_by(Question.source_question_number)
        .all()
    )
    counts: dict[tuple[str | None, str], int] = {}
    sample: list[Question] = []
    for q in all_q:
        key = (q.subject, q.question_type)
        if counts.get(key, 0) >= per_bucket:
            continue
        counts[key] = counts.get(key, 0) + 1
        sample.append(q)
        if len(sample) >= limit:
            break
    return sample


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--upload-id", required=True, help="Real upload to draw the sample from")
    parser.add_argument("--limit", type=int, default=25)
    parser.add_argument("--per-bucket", type=int, default=1, help="Max questions per (subject, question_type)")
    args = parser.parse_args()

    source_upload_id = uuid.UUID(args.upload_id)
    db = SessionLocal()
    try:
        source_upload = db.get(Upload, source_upload_id)
        if source_upload is None:
            print(f"FAIL: no such upload {source_upload_id}")
            return 1

        sample = _pick_sample(db, source_upload_id, args.limit, args.per_bucket)
        if not sample:
            print("FAIL: no classified questions found to sample from.")
            return 1
        print(f"Sampled {len(sample)} question(s) across "
              f"{len({q.subject for q in sample})} subject(s), "
              f"{len({q.question_type for q in sample})} question type(s).")

        # Known-good legacy output, captured BEFORE the copies are created
        # so it can never be contaminated by anything the unified stage does.
        legacy: dict[int, dict] = {}
        for q in sample:
            correct = next((o for o in q.options if o.is_correct), None)
            legacy[q.source_question_number] = {
                "subject": q.subject,
                "chapter": q.chapter,
                "topic": q.topic,
                "difficulty": q.difficulty,
                "correct_option_content": correct.content if correct else None,
                "confidence_score": q.confidence_score,
                "extra": dict(q.extra or {}),
            }

        throwaway_upload = Upload(
            filename=f"unified-comparison-throwaway (source: {source_upload.filename})",
            r2_key=source_upload.r2_key,
            file_size_bytes=source_upload.file_size_bytes,
            uploaded_by=source_upload.uploaded_by,
            status="extracted",
        )
        db.add(throwaway_upload)
        db.flush()

        copy_id_to_source_number: dict[uuid.UUID, int] = {}
        for q in sample:
            copy = Question(
                question_type=q.question_type,
                stem_text=q.stem_text,
                source_page_image_url=q.source_page_image_url,  # same real crop, read-only reuse
                upload_id=throwaway_upload.id,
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
                        question_id=copy.id,
                        option_type=o.option_type,
                        content=o.content,
                        order_index=o.order_index,
                        label=o.label,
                        is_correct=False,  # fresh — the unified stage determines this itself
                    )
                )
            copy_id_to_source_number[copy.id] = q.source_question_number
        db.commit()
        print(f"Created throwaway upload {throwaway_upload.id} with {len(sample)} question copies.")

        job = UnifiedAIJob(upload_id=throwaway_upload.id, status="queued")
        db.add(job)
        db.commit()
        result = run_unified_job(db, job)
        print(f"Unified job result: {result}")

        copies = (
            db.query(Question)
            .options(selectinload(Question.options))
            .filter(Question.upload_id == throwaway_upload.id)
            .all()
        )

        print("\n=== Comparison (legacy vs unified) ===")
        mismatches = 0
        for copy in copies:
            qnum = copy_id_to_source_number[copy.id]
            old = legacy[qnum]
            new_correct = next((o for o in copy.options if o.is_correct), None)

            subject_match = old["subject"] == copy.subject
            chapter_match = old["chapter"] == copy.chapter
            topic_match = old["topic"] == copy.topic
            difficulty_match = old["difficulty"] == copy.difficulty
            answer_match = old["correct_option_content"] == (new_correct.content if new_correct else None)

            if not (subject_match and answer_match):
                mismatches += 1

            print(f"\nQ{qnum} ({copy.question_type}):")
            print(f"  subject:    {old['subject']!r} -> {copy.subject!r}  {'OK' if subject_match else 'DIFF'}")
            print(f"  chapter:    {old['chapter']!r} -> {copy.chapter!r}  {'OK' if chapter_match else 'DIFF'}")
            print(f"  topic:      {old['topic']!r} -> {copy.topic!r}  {'OK' if topic_match else 'DIFF'}")
            print(f"  difficulty: {old['difficulty']!r} -> {copy.difficulty!r}  {'OK' if difficulty_match else 'DIFF'}")
            print(
                f"  answer:     {old['correct_option_content']!r} -> "
                f"{(new_correct.content if new_correct else None)!r}  {'OK' if answer_match else 'DIFF'}"
            )
            print(f"  confidence: {old['confidence_score']} -> {copy.confidence_score}")
            second_pass = (copy.extra or {}).get("validation", {}).get("second_pass", False)
            if second_pass:
                print("  (triggered second independent validation pass — confidence was below threshold)")

        print(f"\n{len(copies) - mismatches}/{len(copies)} questions matched legacy subject+answer exactly.")
        print(f"Throwaway upload {throwaway_upload.id} left in the DB for inspection — "
              f"delete manually once reviewed (never touches the real baseline).")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
