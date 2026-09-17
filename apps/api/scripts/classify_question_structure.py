"""Phase 0 of the structured-question-content initiative — audit only, no
writes. Originally written when every question in the DB was stored with
question_type='single_correct' regardless of actual content shape; Phase 2
has since wired real detection (app.ai_pipeline.question_structure) into
both live extraction engines for NEW ingestions, but the existing bank was
never backfilled (that's Phase 3) — so this script still answers "how many
match_following/assertion_reason/etc. questions do we actually have" against
the live `stem_text`, independent of whatever the stored column says.

READ-ONLY. Touches no database column. Prints counts per detected type plus
a sample of matches per type for manual spot-checking, and separately flags
questions matched by more than one pattern (ambiguous — needs a human call,
not a silent pick) so later phases know how much of the bank is genuinely
clean-cut versus judgment-call territory.

Detection logic lives in app.ai_pipeline.question_structure (shared with the
live pipelines, so this audit's counts and live-pipeline behavior can never
drift apart) — this script only adds the reporting/sampling on top.

    python -m scripts.classify_question_structure            # summary + samples
    python -m scripts.classify_question_structure --sample 20
"""

import argparse
import sys

from app.ai_pipeline.question_structure import classify_structure as classify
from app.core.db import SessionLocal
from app.questions.models import Question


def _preview(text: str, n: int = 100) -> str:
    one = " ".join((text or "").split())
    return (one[:n] + "…") if len(one) > n else one


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", type=int, default=8, help="questions to preview per type")
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    db = SessionLocal()
    try:
        rows = db.query(Question).all()
        print(f"total questions: {len(rows)}\n")

        by_type: dict[str, list[Question]] = {}
        ambiguous: list[tuple[Question, list[str]]] = []

        for q in rows:
            has_figure = bool((q.extra or {}).get("has_figure"))
            matches = classify(q.stem_text or "", has_figure)
            if len(matches) > 1:
                ambiguous.append((q, matches))
            for m in matches:
                by_type.setdefault(m, []).append(q)

        print(f"{'='*70}\nCOUNTS BY DETECTED TYPE (a question can appear in more than one)\n{'='*70}")
        for t, qs in sorted(by_type.items(), key=lambda kv: -len(kv[1])):
            print(f"  {t:<22} {len(qs):>5}")

        print(f"\nunambiguous (exactly one pattern matched): {len(rows) - len(ambiguous)}")
        print(f"ambiguous (more than one pattern matched): {len(ambiguous)}")

        for t, qs in sorted(by_type.items(), key=lambda kv: -len(kv[1])):
            if t == "single_correct":
                continue
            print(f"\n{'-'*70}\nSAMPLE: {t}  ({len(qs)} total)\n{'-'*70}")
            for q in qs[: args.sample]:
                print(f"  Q{q.question_number}  {q.subject}  [{q.id}]")
                print(f"    {_preview(q.stem_text)}")

        if ambiguous:
            print(f"\n{'-'*70}\nSAMPLE: ambiguous (matched more than one pattern)\n{'-'*70}")
            for q, matches in ambiguous[: args.sample]:
                print(f"  Q{q.question_number}  {q.subject}  matched: {matches}")
                print(f"    {_preview(q.stem_text)}")

        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
