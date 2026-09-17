"""Vision recovery for pdf_ingest explanations whose text-layer extraction
came back corrupted/empty — the real "4b-ii vision-recovery queue" referenced
in validation.py's review reasons, which (until this script) was a planned
label with no implementation. Generic across test papers, unlike
vision_recover_step4_questions.py (a one-off hardcoded to a single prior
batch that also never touched explanations at all — only stem/options).

Root cause this recovers from: the solutions PDF's text layer uses a
symbol/equation-editor font (Private-Use-Area glyphs with no recoverable
meaning) and/or lays equations out as many fragment-length lines — both
un-recoverable from the embedded text layer. This re-renders every page of
the SOLUTIONS pdf as an image and reads explanations directly via vision
(extract_solution_page), the same way the original pipeline reads question
pages, then merges guard-passing results back onto the flagged rows by
question_number.

Real Gemini vision calls — one per solution-PDF page (not one per flagged
question), same batching shape as question extraction. ~$0.001-0.003 each.

SCOPE — enforced:
  * Only questions.metadata changes. Within it, only two keys:
      extra["answer_key"]["explanation"]              (same key backfill_pdf_ingest_explanations.py uses)
      extra["pdf_ingest"]["explanation_quality"]       "clean" once guard-passing
    plus extra["pdf_ingest"]["vision_recovered_explanation"] = True/model, and
    a recomputed needs_review flag.
  * Never touches stem_text, options, is_correct, status, confidence_score,
    verification_*, standard, subject.
  * Only guard-passing (non-empty, passes text_quality.assess) explanations
    are written — a guard-failing question stays exactly as it was.

    python -m scripts.vision_recover_explanations --test-paper-id <uuid>            # dry run
    python -m scripts.vision_recover_explanations --test-paper-id <uuid> --apply    # persist
"""

import argparse
import copy
import sys
import uuid

from app.ai_pipeline.extractor import extract_solution_page
from app.ai_pipeline.pdf_ingest.text_quality import assess
from app.ai_pipeline.renderer import page_count, render_page
from app.core import storage
from app.core.db import SessionLocal
from app.questions.models import Question
from app.questions.source_document_models import SourceDocument, TestPaper

RENDER_DPI = 200


def _preview(s: str, n: int = 90) -> str:
    one = " ".join((s or "").split())
    return (one[:n] + "…") if len(one) > n else one


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--test-paper-id", required=True)
    ap.add_argument("--apply", action="store_true", help="persist guard-passing recoveries (default: dry run)")
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    test_paper_id = uuid.UUID(args.test_paper_id)
    db = SessionLocal()
    try:
        tp = db.get(TestPaper, test_paper_id)
        if tp is None:
            print(f"FAIL: no such test_paper {test_paper_id}")
            return 1
        if tp.source_solution_document_id is None or tp.source_question_document_id is None:
            print(f"FAIL: test_paper {test_paper_id} is missing a question/solution document link.")
            return 1

        s_doc = db.get(SourceDocument, tp.source_solution_document_id)
        rows = (
            db.query(Question)
            .filter(
                Question.source_document_id == tp.source_question_document_id,
                Question.extra["pdf_ingest"].isnot(None),
                Question.extra["pdf_ingest"]["explanation_quality"].astext.in_(["corrupted", "empty"]),
            )
            .order_by(Question.question_number)
            .all()
        )
        if not rows:
            print(f"No corrupted/empty-explanation pdf_ingest questions for test_paper {test_paper_id}.")
            return 0
        row_by_number = {q.question_number: q for q in rows}
        flagged = sorted(row_by_number)
        print(f"test_paper: {tp.test_name!r}  flagged (explanation corrupted/empty): {len(flagged)}")
        print(f"  {flagged}")

        # --- render + vision-call every solutions-PDF page ---
        s_bytes = storage.get_bytes(f"source_documents/{s_doc.id}/original.pdf")
        n_pages = page_count(s_bytes)
        print(f"solutions PDF: {n_pages} page(s)")

        explanations: dict[int, object] = {}
        models_used: set[str] = set()
        for p in range(1, n_pages + 1):
            png = render_page(s_bytes, p, dpi=RENDER_DPI).png_bytes
            page_ext, model = extract_solution_page(png, p)
            models_used.add(model)
            for exp in page_ext.explanations:
                prev = explanations.get(exp.question_number)
                if prev is None or len(exp.explanation_text) > len(prev.explanation_text):
                    explanations[exp.question_number] = exp
            got = sorted(e.question_number for e in page_ext.explanations)
            print(f"  page {p}/{n_pages}: {len(got)} explanation(s) via {model} -> {got}", flush=True)
        print(f"models used: {sorted(models_used)}")

        # --- build the diff / plan ---
        plan = []  # (number, old_row, new_text, ok, reason, conf)
        for n in flagged:
            old = row_by_number[n]
            exp = explanations.get(n)
            new_text = (exp.explanation_text if exp else "") or ""
            if exp is None:
                ok, reason = False, "vision did not return this question number on any page"
            elif not new_text.strip():
                ok, reason = False, "vision explanation is empty"
            else:
                tq = assess(new_text)
                ok, reason = (True, "ok") if tq.trusted else (False, "still fails text_quality.assess (" + "; ".join(tq.reasons) + ")")
            plan.append((n, old, new_text, exp.model_confidence if exp else None, ok, reason))

        passing = [p for p in plan if p[4]]
        failing = [p for p in plan if not p[4]]

        print(f"\n{'='*78}\nDIFF  ({len(passing)} pass guard, {len(failing)} fail)\n{'='*78}")
        for n, old, new_text, conf, ok, reason in plan:
            old_text = (old.extra or {}).get("answer_key", {}).get("explanation", "")
            print(f"\n--- Q{n}  {old.subject}  [{'ACCEPT' if ok else 'REJECT: ' + reason}]"
                  f"{f'  vision_conf={conf}' if conf is not None else ''}")
            print(f"    OLD: {_preview(old_text)}")
            print(f"    NEW: {_preview(new_text)}")

        if not args.apply:
            print(f"\nDRY RUN — no writes. {len(passing)}/{len(flagged)} would be updated on --apply; "
                  f"{len(failing)} rejected -> stay flagged.")
            return 0

        written = 0
        for n, old, new_text, conf, ok, reason in passing:
            new_meta = copy.deepcopy(old.extra or {})
            ak = new_meta.setdefault("answer_key", {})
            ak["explanation"] = new_text
            pi = new_meta.setdefault("pdf_ingest", {})
            pi["explanation_quality"] = "clean"
            pi["vision_recovered_explanation"] = True
            pi["vision_recovered_explanation_model"] = sorted(models_used)
            pi["needs_review"] = bool(pi.get("mapping_review_reasons")) or pi.get("explanation_quality", "clean") != "clean"
            old.extra = new_meta
            written += 1
        db.commit()
        print(f"\nAPPLIED — vision-recovered {written} explanation(s). stem_text, options, is_correct, "
              "status, confidence_score, subject unchanged.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
