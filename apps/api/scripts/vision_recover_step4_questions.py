"""Step 4 — question-text vision fallback for the pdf_ingest questions whose
native-text stem/options are PUA/fragment-corrupted (the "[extraction]"
text-quality flag).

Option A, page-level: re-extract the affected question-PDF pages through the
EXISTING vision path (extractor.extract_page, unchanged), keep ONLY the
flagged source_question_number(s) from each page, apply an objective
accept-guard, and — on --apply — merge strictly by question_number.

SCOPE — enforced:
  * Only guard-passing flagged question_numbers are written.
  * Writes: questions.stem_text, questions.confidence_score,
    questions.answer_mapping_confidence, questions.metadata (extra); and
    options.content (matched by printed position).
  * NEVER written: options.is_correct (kept from the deterministic answer
    key), status, verification_*, standard, subject, any non-flagged
    question, any of the 117 clean questions, any explanation.

    python -m scripts.vision_recover_step4_questions          # 7 vision calls + full diff, no writes
    python -m scripts.vision_recover_step4_questions --apply   # persist the guard-passing subset
"""

import argparse
import copy
import json
import sys

from sqlalchemy import update
from sqlalchemy.orm import selectinload

from app.ai_pipeline.extractor import extract_page
from app.ai_pipeline.pdf_ingest.ingest import UploadedFile, run_ingestion
from app.ai_pipeline.pdf_ingest.text_quality import assess
from app.ai_pipeline.renderer import render_page
from app.core import storage
from app.core.db import SessionLocal
from app.questions.models import Option, Question
from app.questions.source_document_models import SourceDocument, TestPaper

RENDER_DPI = 200


def _norm_options(vq):
    """Vision ExtractedOption.order_index is 0-based ('position as printed');
    pdf_ingest option rows are 1-based (aligned to the answer key's
    correct_option number). Sort by the model's printed position and
    re-index 1..N so a merge lines up new text with the existing
    position — and therefore with the existing is_correct — without
    trusting the raw index value."""
    return [o.content for o in sorted(vq.options, key=lambda o: o.order_index)]


def _delims_balanced(s: str) -> bool:
    return (
        s.count("{") == s.count("}")
        and s.count("$") % 2 == 0
        and len(_LEFT.findall(s)) == len(_RIGHT.findall(s))
    )


import re as _re  # noqa: E402
_LEFT = _re.compile(r"\\left(?![a-zA-Z])")
_RIGHT = _re.compile(r"\\right(?![a-zA-Z])")


def _guard(vq, new_stem: str, new_opts: list[str]) -> tuple[bool, str]:
    """Objective only — no "looks better than before" judgement (that soft
    bar has produced false positives elsewhere in this work)."""
    if vq is None:
        return False, "vision did not return this question number"
    if len(new_opts) != 4:
        return False, f"vision returned {len(new_opts)} options, need 4"
    if not new_stem.strip() or any(not o.strip() for o in new_opts):
        return False, "vision stem or an option is empty"
    tq = assess(new_stem + " " + " ".join(new_opts))
    if not tq.trusted:
        return False, "new text still fails text_quality.assess (" + "; ".join(tq.reasons) + ")"
    # Two string-identical options almost always means a misread exponent/
    # sign collapsed one option onto another (real: Q5 [M^1..] -> [M^0..]).
    norm = [" ".join(o.split()).lower() for o in new_opts]
    if len(set(norm)) != 4:
        return False, "two vision options are identical after normalisation (likely a misread)"
    # Unbalanced braces / $ / \left..\right => truncated or malformed LaTeX
    # (real: Q28 '(21.99 \pm 0.9)\text{m' with no closing brace).
    for i, part in enumerate([new_stem, *new_opts]):
        if not _delims_balanced(part):
            return False, f"unbalanced LaTeX delimiters in {'stem' if i == 0 else f'option {i}'}"
    return True, "ok"


def _preview(s: str, n: int = 100) -> str:
    one = " ".join((s or "").split())
    return (one[:n] + "…") if len(one) > n else one


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="persist the guard-passing subset (default: dry run)")
    ap.add_argument("--dump", metavar="PATH", help="write the full raw plan (untruncated old/new) as JSON")
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    db = SessionLocal()
    try:
        rows = (
            db.query(Question)
            .filter(Question.extra["pdf_ingest"].isnot(None))
            .options(selectinload(Question.options))
            .all()
        )
        if not rows:
            print("No pdf_ingest questions found.")
            return 0
        row_by_number = {q.question_number: q for q in rows}
        source_doc_id = next(q.source_document_id for q in rows if q.source_document_id)

        # Pull the exact ingested PDFs back from storage and re-run the
        # CURRENT pipeline in memory — this is the authoritative flagged set
        # and the authoritative "old" stem/options, not the possibly-stale
        # persisted review blob.
        tp = db.query(TestPaper).filter(TestPaper.source_question_document_id == source_doc_id).one()
        q_doc = db.get(SourceDocument, source_doc_id)
        s_doc = db.get(SourceDocument, tp.source_solution_document_id)
        q_bytes = storage.get_bytes(f"source_documents/{source_doc_id}/original.pdf")
        s_bytes = storage.get_bytes(f"source_documents/{s_doc.id}/original.pdf")
        print("Re-running the current pipeline in memory to get the authoritative flagged set…")
        run = run_ingestion(
            UploadedFile(q_doc.file_name, q_bytes), UploadedFile(s_doc.file_name, s_bytes),
            admin_selected_standard=tp.standard, expected_max=180,
        )
        if run.mapping is None:
            print(f"FAIL: in-memory re-run did not pair/extract: {run.report}")
            return 1
        mq = {q.question_number: q for q in run.mapping.questions}
        flagged = sorted(
            n for n, m in mq.items() if any(r.startswith("[extraction]") for r in m.review_reasons)
        )
        pages = sorted({mq[n].source_page for n in flagged})
        print(f"flagged (question-text corrupted): {len(flagged)}")
        print(f"  {flagged}")
        print(f"question-PDF pages to re-extract: {pages}")

        # --- the vision calls ---
        # One retry per page when the first pass doesn't return every flagged
        # number on it — matches the old pipeline's SUSPICIOUS_PAGE re-extract
        # (an incomplete-but-no-error page is a real, usually-transient Gemini
        # failure mode; it very often succeeds on the next attempt).
        flagged_by_page: dict[int, set[int]] = {}
        for n in flagged:
            flagged_by_page.setdefault(mq[n].source_page, set()).add(n)

        vision: dict[int, object] = {}
        models_used = set()
        for p in pages:
            png = render_page(q_bytes, p, dpi=RENDER_DPI).png_bytes
            for attempt in (1, 2):
                page_ext, model = extract_page(png, p)
                models_used.add(model)
                for eq in page_ext.questions:
                    # keep the fullest extraction of a given number across attempts
                    prev = vision.get(eq.source_question_number)
                    if prev is None or len(eq.stem_text) > len(prev.stem_text):
                        vision[eq.source_question_number] = eq
                got = sorted(eq.source_question_number for eq in page_ext.questions)
                missing = sorted(flagged_by_page.get(p, set()) - set(vision))
                print(f"  page {p} attempt {attempt}: vision returned {len(got)} q(s) via {model} -> {got}"
                      f"   | flagged still missing: {missing}")
                if not missing:
                    break
        print(f"models used: {sorted(models_used)}")

        # --- build the diff / plan ---
        plan = []  # (number, old_q_row, new_stem, new_opts(list[str] pos-ordered), pass, reason, new_conf)
        for n in flagged:
            old = row_by_number.get(n)
            vq = vision.get(n)
            new_stem = (vq.stem_text if vq else "") or ""
            new_opts = _norm_options(vq) if vq else []
            ok, reason = _guard(vq, new_stem, new_opts)

            # Recompute confidence exactly as mapping.py would once the
            # "[extraction]" text-quality reasons are resolved: base =
            # present(q, a)/2 (always 1.0 here — every flagged row has stem
            # + answer), minus 0.15 per REMAINING question-scoped reason.
            m = mq[n]
            remaining = [
                r for r in m.review_reasons
                if not r.startswith("[solution]")
                and not r.startswith("[extraction]")
                and r != "no solution/explanation for this number"
            ]
            new_conf = round(max(0.0, 1.0 - 0.15 * len(remaining)), 3) if ok else old.confidence_score
            plan.append((n, old, new_stem, new_opts, ok, reason, new_conf))

        passing = [p for p in plan if p[4]]
        failing = [p for p in plan if not p[4]]

        print(f"\n{'='*78}\nFULL 38-ROW DIFF  ({len(passing)} pass guard, {len(failing)} fail)\n{'='*78}")
        for n, old, new_stem, new_opts, ok, reason, new_conf in plan:
            old_opts = [o.content for o in sorted(old.options, key=lambda o: o.order_index)]
            correct_pos = next((i for i, o in enumerate(sorted(old.options, key=lambda o: o.order_index)) if o.is_correct), None)
            print(f"\n--- Q{n}  page {mq[n].source_page}  {old.subject}  [{'ACCEPT' if ok else 'REJECT: ' + reason}]")
            print(f"    conf {old.confidence_score} -> {new_conf if ok else '(unchanged)'}")
            print(f"    STEM old: {_preview(old.stem_text)}")
            print(f"    STEM new: {_preview(new_stem)}")
            for i in range(4):
                mark = " *" if i == correct_pos else "  "
                o_old = old_opts[i] if i < len(old_opts) else "∅"
                o_new = new_opts[i] if i < len(new_opts) else "∅"
                print(f"    opt{i+1}{mark} old: {_preview(o_old, 70)}")
                print(f"    opt{i+1}{mark} new: {_preview(o_new, 70)}")

        if args.dump:
            dump = []
            for n, old, new_stem, new_opts, ok, reason, new_conf in plan:
                old_sorted = sorted(old.options, key=lambda o: o.order_index)
                dump.append({
                    "question_number": n,
                    "page": mq[n].source_page,
                    "subject": old.subject,
                    "guard_ok": ok,
                    "guard_reason": reason,
                    "correct_position_1based": next((i + 1 for i, o in enumerate(old_sorted) if o.is_correct), None),
                    "old_conf": old.confidence_score,
                    "new_conf": new_conf,
                    "old_stem": old.stem_text,
                    "new_stem": new_stem,
                    "old_options": [o.content for o in old_sorted],
                    "new_options": new_opts,
                })
            with open(args.dump, "w", encoding="utf-8") as fh:
                json.dump(dump, fh, ensure_ascii=False, indent=2)
            print(f"\nwrote full raw plan -> {args.dump}")

        if not args.apply:
            print(f"\nDRY RUN — no writes. {len(passing)}/{len(flagged)} would be updated on --apply; "
                  f"{len(failing)} rejected -> stay flagged (image-crop candidates, separate decision).")
            return 0

        # --- persist: guard-passing only, keyed strictly on question_number ---
        written = 0
        for n, old, new_stem, new_opts, ok, reason, new_conf in passing:
            new_meta = copy.deepcopy(old.extra or {})
            pi = new_meta.setdefault("pdf_ingest", {})
            pi["mapping_review_reasons"] = [
                r for r in (pi.get("mapping_review_reasons") or []) if not r.startswith("[extraction]")
            ]
            pi["vision_recovered"] = True
            pi["vision_recovered_model"] = sorted(models_used)
            pi["needs_review"] = bool(pi["mapping_review_reasons"]) or pi.get("explanation_quality", "clean") != "clean"

            db.execute(
                update(Question).where(Question.question_number == n, Question.source_document_id == source_doc_id).values(
                    stem_text=new_stem,
                    confidence_score=new_conf,
                    answer_mapping_confidence=new_conf,
                    extra=new_meta,
                )
            )
            for pos, content in enumerate(new_opts, start=1):
                db.execute(
                    update(Option).where(Option.question_id == old.id, Option.order_index == pos).values(content=content)
                )
            written += 1
        db.commit()
        print(f"\nAPPLIED — vision-recovered {written} question(s). is_correct, status, subject, standard, "
              f"explanations and every non-flagged question untouched.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
