"""Detects a corruption class vision_recover_stem_options.py's PUA-only
check cannot see: equation-editor content that extracted as ordinary ASCII
with the actual math symbol (√, a fraction bar, a subscript/superscript)
silently dropped, leaving a "token salad" of bare digits, 1-3 letter
fragments, and standalone operators — e.g. an original "√(2mg(h1+h2))"
stored as "( ) 1 2 mg h h +", or a chemical formula's subscript landing
in front of the element instead of after it ("Cl2O7" -> "2 7 Cl O").

Detection logic lives in app.ai_pipeline.pdf_ingest.corruption_detectors,
shared with scripts/vision_recover_stem_options.py's --source=equation mode
so this diagnostic and the actual recovery run never drift apart.

This is diagnostic only: it reads questions.stem_text and options.content,
scores each against three independent pattern signals, and prints a report.
It writes nothing and calls no vision API — the recovery step (same
extract_page + text_quality.assess flow vision_recover_stem_options.py
already uses, via `python -m scripts.vision_recover_stem_options --source
equation`) is a deliberate follow-up once the flagged set has been
reviewed, not something this script does.

Any row already caught by vision_recover_stem_options.py's PUA detector is
excluded here, so the two scripts' affected-question counts don't overlap:
this one is specifically for the PUA-free corruption class.

    python -m scripts.detect_equation_corruption              # full report
    python -m scripts.detect_equation_corruption --sample 40  # more examples per signal
    python -m scripts.detect_equation_corruption --subject Physics
"""

import argparse
import sys
from dataclasses import dataclass

from sqlalchemy.orm import selectinload

from app.ai_pipeline.pdf_ingest.corruption_detectors import classify_equation_corruption, has_pua
from app.core.db import SessionLocal
from app.questions.models import Option, Question


@dataclass
class Finding:
    signal: str
    field: str  # "stem" or f"option[{label}]"
    content: str


def _preview(s: str, n: int = 90) -> str:
    one = " ".join((s or "").split())
    return (one[:n] + "…") if len(one) > n else one


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", type=int, default=15, help="examples to print per signal")
    ap.add_argument("--subject", default=None, help="restrict to one subject (exact match)")
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    db = SessionLocal()
    try:
        query = db.query(Question).options(selectinload(Question.options)).filter(Question.is_retired.is_(False))
        if args.subject:
            query = query.filter(Question.subject == args.subject)
        rows = query.all()

        by_signal: dict[str, list[tuple[Question, Finding]]] = {
            "empty_parens": [],
            "leading_subscript_formula": [],
            "token_salad": [],
            "consecutive_digits": [],
            "inline_digit_formula": [],
        }
        flagged_question_ids: set = set()
        skipped_pua = 0

        for q in rows:
            if has_pua(q.stem_text or "") or any(has_pua(o.content or "") for o in q.options):
                skipped_pua += 1
                continue

            stem_signal = classify_equation_corruption(q.stem_text or "")
            if stem_signal:
                by_signal[stem_signal].append((q, Finding(stem_signal, "stem", q.stem_text)))
                flagged_question_ids.add(q.id)

            for o in q.options:
                opt_signal = classify_equation_corruption(o.content or "")
                if opt_signal:
                    by_signal[opt_signal].append((q, Finding(opt_signal, f"option[{o.label}]", o.content)))
                    flagged_question_ids.add(q.id)

        total_flagged = sum(len(v) for v in by_signal.values())
        print(f"questions scanned:        {len(rows)}")
        print(f"skipped (already PUA-flagged, owned by vision_recover_stem_options.py): {skipped_pua}")
        print(f"distinct questions flagged: {len(flagged_question_ids)}")
        print(f"total flagged fields:      {total_flagged}")

        for signal, items in by_signal.items():
            print(f"\n{'='*78}\nSIGNAL: {signal}  ({len(items)} field(s))\n{'='*78}")
            for q, finding in items[: args.sample]:
                print(f"  Q{q.question_number} ({q.id})  {q.subject or '?'}  [{finding.field}]")
                print(f"    {_preview(finding.content)}")
            if len(items) > args.sample:
                print(f"  ... and {len(items) - args.sample} more")

        print(
            f"\nDIAGNOSTIC ONLY — nothing written, no vision calls made. "
            f"{len(flagged_question_ids)} question(s) would need a vision-recovery pass: "
            f"python -m scripts.vision_recover_stem_options --source equation"
        )
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
