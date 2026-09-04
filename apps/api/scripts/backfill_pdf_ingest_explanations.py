"""Backfill worked-solution explanations onto pdf_ingest questions that
were persisted before 4b-i (when persist_ingestion parsed explanation_text
and then dropped it — see QUESTION_BANK_PIPELINE.md).

DETERMINISTIC. No AI, no cost. Re-runs exactly the same slicing the live
pipeline uses (pipeline.extract's "Hints & Solutions" split -> solution_parser
.parse_solutions) against the ALREADY-STORED solution PDF, then joins the
result onto existing rows by question_number.

SCOPE — enforced, not just intended: the ONLY column written is
`questions.metadata`. Within it, only two keys change:
  * extra["answer_key"]["explanation"]        (the verbatim solution text)
  * extra["pdf_ingest"]["explanation_quality"] ("clean" | "corrupted" | "empty")
stem_text, options, is_correct, status, confidence_score, verification_*,
standard, subject — none are read for update or written. Every other key
already in `metadata` is carried through untouched.

    python -m scripts.backfill_pdf_ingest_explanations              # dry run, sample diff
    python -m scripts.backfill_pdf_ingest_explanations --sample 25  # bigger dry-run sample
    python -m scripts.backfill_pdf_ingest_explanations --apply      # write (metadata only)
"""

import argparse
import copy
import sys

from sqlalchemy import update

from app.ai_pipeline.pdf_ingest.pipeline import HINTS_HEADER_RE
from app.ai_pipeline.pdf_ingest.solution_parser import parse_solutions
from app.core import storage
from app.core.db import SessionLocal
from app.questions.models import Question
from app.questions.source_document_models import SourceDocument, TestPaper
from app.ai_pipeline.renderer import extract_text_layer, page_count

# The one and only column this script may touch. The ORM attribute is
# `Question.extra`; it maps to the DB column `questions.metadata` (see
# questions/models.py). No other column is read for update or written.
WRITEABLE_ATTR = "extra"


def _solution_full_text(pdf_bytes: bytes) -> str:
    return "".join(extract_text_layer(pdf_bytes, p) for p in range(1, page_count(pdf_bytes) + 1))


def _quality_of(parsed) -> str:
    """Same rule mapping.py uses so a backfilled row is indistinguishable
    from a freshly-ingested one."""
    if not (parsed.explanation_text or "").strip():
        return "empty"
    if parsed.text_quality is not None and not parsed.text_quality.trusted:
        return "corrupted"
    return "clean"


def _preview(text: str, n: int = 90) -> str:
    one_line = " ".join((text or "").split())
    return (one_line[:n] + "…") if len(one_line) > n else one_line


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="write changes (default: dry run)")
    parser.add_argument("--sample", type=int, default=15, help="dry-run: rows to show, spanning each quality bucket")
    args = parser.parse_args()

    # Explanation text carries em-dashes, ±, superscripts etc.; the Windows
    # console is cp1252 by default and would crash mid-report otherwise.
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    db = SessionLocal()
    try:
        rows = (
            db.query(Question)
            .filter(Question.extra["pdf_ingest"].isnot(None))
            .order_by(Question.question_number)
            .all()
        )
        if not rows:
            print("No pdf_ingest questions found — nothing to backfill.")
            return 0

        # Resolve the solution PDF via the question-paper SourceDocument each
        # row points at -> its TestPaper -> the paired solution document.
        by_source_doc: dict = {}
        for q in rows:
            by_source_doc.setdefault(q.source_document_id, []).append(q)

        solutions_by_number: dict[int, object] = {}
        for source_doc_id, group in by_source_doc.items():
            if source_doc_id is None:
                print(f"WARN: {len(group)} question(s) have no source_document_id — skipped.")
                continue
            tp = (
                db.query(TestPaper)
                .filter(TestPaper.source_question_document_id == source_doc_id)
                .one_or_none()
            )
            if tp is None or tp.source_solution_document_id is None:
                print(f"WARN: no paired solution document for source_document_id={source_doc_id} — {len(group)} skipped.")
                continue
            sol_doc = db.get(SourceDocument, tp.source_solution_document_id)
            key = f"source_documents/{sol_doc.id}/original.pdf"
            print(f"Fetching stored solution PDF: {key}")
            sol_bytes = storage.get_bytes(key)

            full_text = _solution_full_text(sol_bytes)
            split_pos = full_text.find(HINTS_HEADER_RE)
            if split_pos == -1:
                print(f"FAIL: '{HINTS_HEADER_RE}' heading not found in {sol_doc.file_name} — cannot slice explanations.")
                return 1
            hints_block = full_text[split_pos + len(HINTS_HEADER_RE):]
            for parsed in parse_solutions(hints_block, expected_max=max(q.question_number or 0 for q in group)):
                solutions_by_number[parsed.question_number] = parsed

        # Build the per-row plan.
        planned = []  # (question, new_explanation, new_quality)
        for q in rows:
            parsed = solutions_by_number.get(q.question_number)
            if parsed is None:
                planned.append((q, "", "empty"))
                continue
            planned.append((q, parsed.explanation_text or "", _quality_of(parsed)))

        # --- report ---
        non_empty = sum(1 for _, e, _ in planned if e.strip())
        buckets = {"clean": 0, "corrupted": 0, "empty": 0}
        for _, _, qual in planned:
            buckets[qual] += 1
        already = sum(
            1 for q, _, _ in planned
            if ((q.extra or {}).get("answer_key") or {}).get("explanation", "").strip()
        )

        print(f"\npdf_ingest questions:            {len(planned)}")
        print(f"already have a stored explanation: {already}")
        print(f"would gain a non-empty explanation: {non_empty}")
        print(f"explanation_quality after backfill: {buckets}   (sums to {sum(buckets.values())})")
        print(f"  clean      -> shippable as-is once persisted")
        print(f"  corrupted  -> the real 4b-ii vision-recovery queue")
        print(f"  empty      -> no explanation block in the source PDF at all")

        # --- sample diff: an even spread across the three quality buckets,
        # preferring rows that were previously needs_review so the reviewer
        # sees the "was flagged, now has a clean explanation" cases. ---
        per_bucket = max(1, args.sample // 3)
        picks = []
        for bucket in ("clean", "corrupted", "empty"):
            in_bucket = [(q, e, qual) for q, e, qual in planned if qual == bucket]
            in_bucket.sort(
                key=lambda t: not ((t[0].extra or {}).get("pdf_ingest") or {}).get("needs_review", False)
            )
            picks.extend(in_bucket[:per_bucket])
        print(f"\n--- sample diff ({len(picks)} rows: up to {per_bucket} per quality bucket, flagged-first) ---")
        for q, e, qual in picks:
            was_flagged = bool(((q.extra or {}).get("pdf_ingest") or {}).get("needs_review"))
            old = ((q.extra or {}).get("answer_key") or {}).get("explanation", "")
            print(f"\nQ{q.question_number:>3}  {q.subject:<9}  quality={qual}  previously_needs_review={was_flagged}")
            print(f"   old: {_preview(old) or '(nothing stored)'}")
            print(f"   new: {_preview(e) or '(no explanation block in source)'}")

        if not args.apply:
            print(f"\nDRY RUN — nothing written. Re-run with --apply to write (column '{WRITEABLE_COLUMN}' only).")
            return 0

        # --- apply: questions.metadata (ORM: Question.extra) column only ---
        written = 0
        for q, new_expl, new_qual in planned:
            new_meta = copy.deepcopy(q.extra or {})
            new_meta.setdefault("answer_key", {})
            new_meta["answer_key"]["explanation"] = new_expl
            new_meta.setdefault("pdf_ingest", {})
            new_meta["pdf_ingest"]["explanation_quality"] = new_qual
            db.execute(
                update(Question)
                .where(Question.id == q.id)
                .values(**{WRITEABLE_ATTR: new_meta})  # explicitly the only column
            )
            written += 1
        db.commit()
        print(f"\nAPPLIED — updated questions.metadata (Question.{WRITEABLE_ATTR}) on {written} row(s). No other column touched.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
