"""Structured-question-content initiative, Phase 3: backfill the existing
2,678 questions persisted before Phase 2 wired real detection into the live
extraction engines — every one of them was written with question_type
hardcoded to single_correct and structured_content left NULL (see Phase 0's
audit and Phase 1's migration).

Reuses the EXACT SAME detection app.ai_pipeline.question_structure uses on
every new ingestion (Phase 2) — one source of truth, so a question ingested
today and this backfill run against an equivalent already-stored question
give identical results.

DETERMINISTIC. No AI, no cost, no re-extraction, no re-OCR — reads the
already-stored stem_text and extra.has_figure exactly as-is.

SCOPE — enforced, not just intended: the only columns written are
  * questions.question_type
  * questions.structured_content
Never touches: status, extra, needs_review flags, confidence scores,
subject/chapter/difficulty, options, or anything else. Many of these rows
are already admin-approved/live — this backfill must not disturb that
review state. It's safe to touch question_type/structured_content on those
rows specifically because nothing in the student-facing test-taking flow or
grading logic branches on either column today (audited before writing this
script: app/tests/router.py only passes question_type through in the API
response shape; the frontend has zero type-aware rendering yet — see the
Phase 2 scoping note). A row whose detected (question_type,
structured_content) already matches what's stored is skipped, so this is
safe to re-run.

Rows where a structural type is detected but structured_content can't be
confidently parsed (e.g. a "A."-style match_following table, or List-I
content missing upstream) still get question_type written — that's real,
useful metadata on its own — but structured_content stays NULL and the row
is listed separately in the report as a residual needing either manual
entry or a future, EXPLICITLY-approved Gemini-assisted pass. This script
never spends AI/API quota on its own.

    python -m scripts.backfill_structured_content              # dry run, sample diff
    python -m scripts.backfill_structured_content --sample 25  # bigger dry-run sample
    python -m scripts.backfill_structured_content --apply       # write
"""

import argparse
import sys

from sqlalchemy import update

from app.ai_pipeline.question_structure import classify_and_extract
from app.core.db import SessionLocal
from app.questions.models import Question


def _preview(text: str | None, n: int = 90) -> str:
    text = text or ""
    return (text[:n] + "…") if len(text) > n else text


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="write changes (default: dry run)")
    parser.add_argument("--sample", type=int, default=15, help="dry-run: number of changed rows to preview per section")
    args = parser.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    db = SessionLocal()
    try:
        questions = db.query(Question).all()

        type_changes: list[tuple[Question, str, str]] = []  # (q, old_type, new_type)
        structure_fills: list[tuple[Question, dict]] = []  # (q, new_structured_content)
        # Only rows classify_and_extract itself flagged with a reason — i.e.
        # a genuinely structural type (assertion_reason/statement_pair/
        # multi_statement_count/match_following) whose content couldn't be
        # confidently parsed, or a genuinely ambiguous type resolution.
        # image_dependent has no structured_content concept at all (a
        # rendering hint, not a data structure) and correctly never appears
        # here — it's not a gap.
        residual_unparsed: list[tuple[Question, str, list[str]]] = []  # (q, detected_type, reasons)

        for q in questions:
            has_figure = bool((q.extra or {}).get("has_figure"))
            new_type, structured, reasons = classify_and_extract(q.stem_text or "", has_figure)

            if new_type != q.question_type:
                type_changes.append((q, q.question_type, new_type))
            if structured is not None and q.structured_content != structured:
                structure_fills.append((q, structured))
            if reasons:
                residual_unparsed.append((q, new_type, reasons))

        print(f"questions scanned:                        {len(questions)}")
        print(f"  question_type would change:             {len(type_changes)}")
        print(f"  structured_content would fill:          {len(structure_fills)}")
        print(f"  residual (unparsed/ambiguous, flagged):  {len(residual_unparsed)}")

        by_new_type: dict[str, int] = {}
        for _q, _old, new in type_changes:
            by_new_type[new] = by_new_type.get(new, 0) + 1
        print(f"\nquestion_type change breakdown: {by_new_type}")

        print(f"\n--- sample question_type changes (up to {args.sample}) ---")
        for q, old, new in type_changes[: args.sample]:
            print(f"  Q{q.question_number} ({q.id})  {old} -> {new}")

        print(f"\n--- sample structured_content fills (up to {args.sample}) ---")
        for q, structured in structure_fills[: args.sample]:
            print(f"  Q{q.question_number} ({q.id})  [{q.question_type}]  keys={list(structured.keys())}")

        if residual_unparsed:
            print(
                f"\n--- residual: structural type detected but structure NOT confidently parsed, or "
                f"ambiguous ({len(residual_unparsed)} total — needs manual entry or a future "
                f"explicitly-approved Gemini-assisted pass) ---"
            )
            for q, new_type, reasons in residual_unparsed:
                print(f"  Q{q.question_number} ({q.id})  {new_type}  {reasons}")
                print(f"    {_preview(q.stem_text)!r}")

        if not args.apply:
            print(
                f"\nDRY RUN — nothing written. {len(type_changes)} question_type change(s), "
                f"{len(structure_fills)} structured_content fill(s) on --apply."
            )
            return 0

        structure_by_id = {q.id: s for q, s in structure_fills}
        type_by_id = {q.id: new for q, _old, new in type_changes}
        touched_ids = set(structure_by_id) | set(type_by_id)
        for qid in touched_ids:
            values: dict = {}
            if qid in type_by_id:
                values["question_type"] = type_by_id[qid]
            if qid in structure_by_id:
                values["structured_content"] = structure_by_id[qid]
            db.execute(update(Question).where(Question.id == qid).values(**values))

        db.commit()
        print(f"\nAPPLIED — updated {len(touched_ids)} question row(s) (question_type and/or structured_content only).")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
