"""Run answer-key generation for only specific questions (by printed question
number) of an upload — not the general "every unanswered question" scope
the AnswerKeyJob endpoints use.

Exists for the same reason scripts/validate_pages.py does: a representative
sample needs to be run and quality-checked BEFORE spending the same call on
the full 180-question baseline. No AnswerKeyJob row is created — this is a
scoped, one-off validation run, same reasoning as validate_pages.py not
creating a ValidationJob row.

    python -m scripts.answer_key_sample --upload-id <uuid> --questions 1,2,3,46,51
"""

import argparse
import sys
import uuid

from sqlalchemy.orm import selectinload

from app.ai_pipeline.answer_key_service import _generate_one, _to_pending, apply_answer_key_result
from app.core.config import get_settings
from app.core.db import SessionLocal
from app.core.parallel import run_concurrent
from app.questions.ingestion_models import Upload
from app.questions.models import Question


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--upload-id", required=True)
    parser.add_argument("--questions", required=True, help="Comma-separated source_question_number list")
    args = parser.parse_args()

    upload_id = uuid.UUID(args.upload_id)
    question_numbers = [int(n) for n in args.questions.split(",")]
    settings = get_settings()

    db = SessionLocal()
    try:
        if db.get(Upload, upload_id) is None:
            print(f"FAIL: no such upload {upload_id}")
            return 1

        questions = (
            db.query(Question)
            .options(selectinload(Question.options))
            .filter(
                Question.upload_id == upload_id,
                Question.source_question_number.in_(question_numbers),
                Question.answer_key_confidence.is_(None),
            )
            .order_by(Question.source_question_number)
            .all()
        )
        print(f"Generating answer keys for {len(questions)} question(s): {question_numbers}")
        if not questions:
            return 0

        by_id = {q.id: q for q in questions}
        pending = [_to_pending(q) for q in questions]

        done = 0
        failed: list[str] = []
        for r in run_concurrent(
            pending, _generate_one, max_workers=settings.ai_pipeline_max_workers, max_retries=2,
        ):
            pending_q = r.item
            question = by_id[pending_q.id]
            if r.ok:
                try:
                    apply_answer_key_result(question, r.result["result"], r.result["model_used"])
                    db.commit()
                    done += 1
                    print(f"Q{question.source_question_number}: answer_key_confidence="
                          f"{question.answer_key_confidence:.2f} ({r.attempts} attempt(s))")
                except ValueError as exc:
                    failed.append(str(question.source_question_number))
                    print(f"Q{question.source_question_number}: FAILED to apply: {exc}")
            else:
                failed.append(str(question.source_question_number))
                print(f"Q{question.source_question_number}: FAILED after {r.attempts} attempt(s): {r.error}")

        print(f"\nDone: {done}/{len(questions)} answered.")
        if failed:
            print(f"Still failing: {failed}")
            return 1
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
