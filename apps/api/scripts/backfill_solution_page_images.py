"""Render + store the SOLUTION-PDF page each pdf_ingest question's worked
solution sits on, and record it on the question — so the admin editor can
show the real source when an explanation needs manual correction (the
editor only has the QUESTION page image today).

Mirrors what persistence.py already does for question pages:
  source_documents/<solution_doc_id>/pages/page-NNNN.png

SCOPE — enforced:
  * questions.metadata: adds only pdf_ingest.solution_page_number and
    pdf_ingest.solution_page_image_key. Nothing else in metadata, and no
    other column, is read for update or written.
  * storage: uploads NEW page-image objects under the solution document's
    own prefix. No existing object is overwritten (these keys don't exist
    yet) and no question-page image is touched.

    python -m scripts.backfill_solution_page_images            # dry run
    python -m scripts.backfill_solution_page_images --apply     # render, upload, write metadata
"""

import argparse
import copy
import sys

from sqlalchemy import update

from app.ai_pipeline.pdf_ingest.pipeline import HINTS_HEADER_RE
from app.ai_pipeline.pdf_ingest.solution_parser import ANCHOR_RE
from app.ai_pipeline.renderer import page_count, render_page
from app.core import storage
from app.core.db import SessionLocal
from app.ai_pipeline.renderer import extract_text_layer
from app.questions.models import Question
from app.questions.source_document_models import SourceDocument, TestPaper

RENDER_DPI = 200


def _solution_page_offsets(pdf_bytes: bytes) -> tuple[str, list[tuple[int, int]]]:
    """Full text + [(char_offset, page_number), …] ascending, so an anchor's
    stream position maps back to its printed page."""
    offsets: list[tuple[int, int]] = []
    full = ""
    for p in range(1, page_count(pdf_bytes) + 1):
        offsets.append((len(full), p))
        full += extract_text_layer(pdf_bytes, p)
    return full, offsets


def _page_of(pos: int, offsets: list[tuple[int, int]]) -> int:
    page = offsets[0][1]
    for start, pnum in offsets:
        if pos >= start:
            page = pnum
        else:
            break
    return page


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="render + upload + write metadata (default: dry run)")
    ap.add_argument("--sample", type=int, default=12)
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
            .order_by(Question.question_number)
            .all()
        )
        if not rows:
            print("No pdf_ingest questions.")
            return 0

        source_doc_id = next(q.source_document_id for q in rows if q.source_document_id)
        tp = db.query(TestPaper).filter(TestPaper.source_question_document_id == source_doc_id).one()
        sol_doc = db.get(SourceDocument, tp.source_solution_document_id)
        sol_key = f"source_documents/{sol_doc.id}/original.pdf"
        print(f"solution document: {sol_doc.file_name}  ({sol_key})")
        sol_bytes = storage.get_bytes(sol_key)

        full, offsets = _solution_page_offsets(sol_bytes)
        split = full.find(HINTS_HEADER_RE)
        if split == -1:
            print(f"FAIL: '{HINTS_HEADER_RE}' heading not found in the solutions PDF.")
            return 1
        hints_start = split + len(HINTS_HEADER_RE)

        # question_number -> solution page (first restated "N. (opt)" anchor)
        page_by_number: dict[int, int] = {}
        for m in ANCHOR_RE.finditer(full[hints_start:]):
            n = int(m.group("num"))
            if 1 <= n <= 180 and n not in page_by_number:
                page_by_number[n] = _page_of(hints_start + m.start(), offsets)

        matched = [q for q in rows if q.question_number in page_by_number]
        missing = sorted(q.question_number for q in rows if q.question_number not in page_by_number)
        pages_needed = sorted({page_by_number[q.question_number] for q in matched})

        print(f"\npdf_ingest questions:        {len(rows)}")
        print(f"solution page resolved:      {len(matched)}")
        print(f"no solution anchor (skip):   {missing}   (expect [134] — no Hints entry)")
        print(f"distinct solution pages:     {pages_needed}  ({len(pages_needed)} renders)")

        print(f"\nsample (question -> solution page):")
        for q in matched[: args.sample]:
            print(f"  Q{q.question_number:>3}  -> solution page {page_by_number[q.question_number]}"
                  f"   key: source_documents/{sol_doc.id}/pages/page-{page_by_number[q.question_number]:04d}.png")

        if not args.apply:
            print("\nDRY RUN — no render, no upload, no write. "
                  "--apply renders the pages, uploads them, and adds "
                  "pdf_ingest.solution_page_number / solution_page_image_key to metadata only.")
            return 0

        # render + upload each needed page once
        page_key: dict[int, str] = {}
        for p in pages_needed:
            rendered = render_page(sol_bytes, p, dpi=RENDER_DPI)
            key = f"source_documents/{sol_doc.id}/pages/page-{p:04d}.png"
            storage.put_bytes(key, rendered.png_bytes, "image/png")
            page_key[p] = key
            print(f"  uploaded {key}")

        # write metadata only
        n = 0
        for q in matched:
            p = page_by_number[q.question_number]
            new_meta = copy.deepcopy(q.extra or {})
            pi = new_meta.setdefault("pdf_ingest", {})
            pi["solution_page_number"] = p
            pi["solution_page_image_key"] = page_key[p]
            db.execute(update(Question).where(Question.id == q.id).values(extra=new_meta))
            n += 1
        db.commit()
        print(f"\nAPPLIED — {len(pages_needed)} solution page image(s) uploaded; "
              f"pdf_ingest.solution_page_* written to metadata on {n} question(s). Nothing else touched.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
