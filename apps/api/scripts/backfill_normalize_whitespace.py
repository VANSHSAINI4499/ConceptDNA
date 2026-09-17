"""Backfill: collapse the PDF/OCR source's raw line-wrap breaks into spaces
across already-persisted questions and options (real paragraph breaks kept).

Companion to the Phase A pipeline fix (pdf_ingest/persistence.py and
local_extraction/persist.py now call this same normalize_text() on every
NEW row) — this script re-applies it to rows written before that fix.

DETERMINISTIC. No AI, no cost, no re-extraction. Reads the already-stored
text and re-flows its whitespace with the same, already-tested
local_extraction.text_normalizer.normalize_text() the live pipeline now
uses. It does not touch content: no words are added, removed, or
reordered — only whitespace changes.

SCOPE — enforced, not just intended: the only columns written are
  * questions.stem_text
  * questions.metadata -> answer_key.explanation  (only if it's a plain
    string; a "corrupted"/"empty" explanation's characters are unchanged
    content-wise, still re-flowed the same way, and stays exactly as
    flagged — this script never touches explanation_quality)
  * options.content
Never touches: is_correct, status, confidence_score, verification_*,
standard, subject, chapter, difficulty, fingerprint, or any other
metadata key. A row whose normalized text is byte-identical to what's
already stored is skipped (not written), so this is safe to re-run.

    python -m scripts.backfill_normalize_whitespace                # dry run, sample diff
    python -m scripts.backfill_normalize_whitespace --sample 25    # bigger dry-run sample
    python -m scripts.backfill_normalize_whitespace --apply        # write
"""

import argparse
import copy
import sys

from sqlalchemy import update
from sqlalchemy.orm import selectinload

from app.ai_pipeline.local_extraction.text_normalizer import normalize_text
from app.core.db import SessionLocal
from app.questions.models import Option, Question


def _preview(text: str, n: int = 70) -> str:
    return (text[:n] + "…") if len(text) > n else text


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="write changes (default: dry run)")
    parser.add_argument("--sample", type=int, default=15, help="dry-run: number of changed rows to preview")
    args = parser.parse_args()

    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    db = SessionLocal()
    try:
        questions = db.query(Question).options(selectinload(Question.options)).all()

        stem_changes: list[tuple[Question, str, str]] = []  # (question, old, new)
        explanation_changes: list[tuple[Question, str, str]] = []
        option_changes: list[tuple[Option, str, str]] = []

        for q in questions:
            old_stem = q.stem_text or ""
            new_stem = normalize_text(old_stem)
            if new_stem != old_stem:
                stem_changes.append((q, old_stem, new_stem))

            old_expl = ((q.extra or {}).get("answer_key") or {}).get("explanation")
            if isinstance(old_expl, str) and old_expl:
                new_expl = normalize_text(old_expl)
                if new_expl != old_expl:
                    explanation_changes.append((q, old_expl, new_expl))

            for opt in q.options:
                old_content = opt.content or ""
                new_content = normalize_text(old_content)
                if new_content != old_content:
                    option_changes.append((opt, old_content, new_content))

        total_questions = len(questions)
        total_options = sum(len(q.options) for q in questions)

        print(f"questions scanned:            {total_questions}")
        print(f"  stem_text would change:     {len(stem_changes)}")
        print(f"  explanation would change:   {len(explanation_changes)}")
        print(f"options scanned:              {total_options}")
        print(f"  content would change:       {len(option_changes)}")

        print(f"\n--- sample stem_text diff (up to {args.sample}) ---")
        for q, old, new in stem_changes[: args.sample]:
            print(f"\nQ{q.question_number}  ({q.id})")
            print(f"   old: {_preview(old)!r}")
            print(f"   new: {_preview(new)!r}")

        print(f"\n--- sample explanation diff (up to {args.sample}) ---")
        for q, old, new in explanation_changes[: args.sample]:
            print(f"\nQ{q.question_number}  ({q.id})")
            print(f"   old: {_preview(old)!r}")
            print(f"   new: {_preview(new)!r}")

        print(f"\n--- sample option diff (up to {args.sample}) ---")
        for opt, old, new in option_changes[: args.sample]:
            print(f"\noption {opt.id}  (question_id={opt.question_id})")
            print(f"   old: {_preview(old)!r}")
            print(f"   new: {_preview(new)!r}")

        if not args.apply:
            total_changed_rows = len(stem_changes) + len(explanation_changes) + len(option_changes)
            print(f"\nDRY RUN — nothing written. {total_changed_rows} row-field(s) would change on --apply.")
            return 0

        written_questions = 0
        changed_question_ids = {q.id for q, _, _ in stem_changes} | {q.id for q, _, _ in explanation_changes}
        stem_by_id = {q.id: new for q, _, new in stem_changes}
        expl_by_id = {q.id: new for q, _, new in explanation_changes}
        for qid in changed_question_ids:
            q = next(q for q in questions if q.id == qid)
            values: dict = {}
            if qid in stem_by_id:
                values["stem_text"] = stem_by_id[qid]
            if qid in expl_by_id:
                new_meta = copy.deepcopy(q.extra or {})
                new_meta.setdefault("answer_key", {})
                new_meta["answer_key"]["explanation"] = expl_by_id[qid]
                values["extra"] = new_meta
            db.execute(update(Question).where(Question.id == qid).values(**values))
            written_questions += 1

        written_options = 0
        for opt, _, new in option_changes:
            db.execute(update(Option).where(Option.id == opt.id).values(content=new))
            written_options += 1

        db.commit()
        print(
            f"\nAPPLIED — updated {written_questions} question row(s) "
            f"(stem_text and/or metadata.answer_key.explanation) and "
            f"{written_options} option row(s) (content). No other column touched."
        )
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
