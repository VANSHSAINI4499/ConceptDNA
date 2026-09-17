"""One-time backfill: re-run topic_normalizer.normalize_topic() over every
already-classified pdf_ingest question and canonicalise `questions.topic` in
place. Pure string normalization — no LLM calls, no cost, deterministic.

Only touches `topic`. `chapter`/`difficulty`/`subject`/`confidence_score`
are untouched.

    python -m scripts.normalize_existing_topics            # show diff
    python -m scripts.normalize_existing_topics --apply
"""

import argparse
import sys

import app.questions.ingestion_models  # noqa: F401
import app.questions.source_document_models  # noqa: F401

from app.ai_pipeline.topic_normalizer import normalize_topic
from app.core.db import SessionLocal
from app.questions.models import Question


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    db = SessionLocal()
    try:
        rows = (
            db.query(Question)
            .filter(Question.extra["pdf_ingest"].isnot(None), Question.topic.isnot(None))
            .order_by(Question.question_number)
            .all()
        )
        changed = 0
        unmatched: list[tuple[int, str]] = []
        for q in rows:
            canon, matched = normalize_topic(q.topic, q.chapter)
            if not matched:
                unmatched.append((q.question_number, q.topic))
            if canon and canon != q.topic:
                print(f"Q{q.question_number:<4} {q.chapter:<38} {q.topic!r:60} -> {canon!r}")
                changed += 1
                if args.apply:
                    q.topic = canon

        if args.apply and changed:
            db.commit()

        print(f"\n--- summary ---")
        print(f"rows scanned: {len(rows)}   rows changed: {changed}")
        print(f"still-ambiguous (flagged, left as cleaned-not-raw): {unmatched or 'none'}")
        print("DRY RUN — nothing written." if not args.apply else f"APPLIED — {changed} topic(s) updated.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
