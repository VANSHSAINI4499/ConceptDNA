"""Vision recovery for questions whose STEM or OPTIONS (not explanations —
see vision_recover_explanations.py for that) came back corrupted from a
text-layer/OCR read of the QUESTION paper.

Two independent, non-overlapping corruption classes, selected with
--source (default: pua, the original behavior of this script):

  * --source pua (default): Private-Use-Area glyphs from an equation-editor
    font with no recoverable meaning, the corruption class that motivated
    the vision-first pipeline in the first place.
  * --source equation: the symbol was dropped entirely instead of
    substituted — plain-ASCII "token salad" (bare digits, 1-3 letter
    fragments, standalone operators) or a chemical subscript printed before
    its element instead of after it. Found and scoped by
    scripts/detect_equation_corruption.py; run that first to review the
    flagged set before recovering it here.
  * --source all: either class.

Both classes share everything downstream of detection: the same
extract_page vision call, the same text_quality.assess guard, the same
position-matched option rewrite, the same --ids scoping.

Unlike vision_recover_explanations.py, this does NOT blind-scan every page
of the source document — each affected question already has its own stored
source_page_number from the original extraction, so only the pages that
actually contain a flagged question are rendered and read.

Real Gemini vision calls — one per DISTINCT (source_document_id, page)
pair actually needed, not one per flagged question. ~$0.001-0.003 each.

SCOPE — enforced, not just intended:
  * Only questions.stem_text and options.content ever change.
  * stem_text is only overwritten if the OLD stem_text contained a
    Private-Use-Area glyph.
  * A specific option's content is only overwritten if THAT option's OLD
    content contained a Private-Use-Area glyph — a question's already-clean
    options are left untouched even when its stem or a sibling option gets
    fixed.
  * Options are matched to the freshly-extracted ones by POSITION (both
    lists sorted by their own order_index), never by comparing order_index
    values directly: schemas.ExtractedOption.order_index is documented
    0-based ("0-based position as printed") while the stored DB
    options.order_index is 1-based — matching by raw value would silently
    misalign every option's recovered text onto the wrong row.
  * A question is skipped entirely (nothing written) if the freshly
    extracted option count doesn't match the stored option count, so a
    position-based mismatch can never happen.
  * A question's re-extraction is accepted or rejected as a whole, via the
    same text_quality.assess() guard the live pipeline uses on the combined
    new stem+options text — only accepted questions get anything written,
    and only their specific PUA-flagged fields.
  * Never touches is_correct, option count/label/image_url, question_type,
    structured_data, status, confidence_score, verification_*, standard,
    subject, chapter, or difficulty.

    python -m scripts.vision_recover_stem_options                       # dry run, PUA, sample diff
    python -m scripts.vision_recover_stem_options --sample 25           # bigger dry-run sample
    python -m scripts.vision_recover_stem_options --source equation     # dry run, equation-corruption class
    python -m scripts.vision_recover_stem_options --source all --apply  # persist both classes
"""

import argparse
import sys

from sqlalchemy import update
from sqlalchemy.orm import selectinload

from app.ai_pipeline.extractor import extract_page
from app.ai_pipeline.pdf_ingest.corruption_detectors import has_equation_corruption, has_pua
from app.ai_pipeline.pdf_ingest.text_quality import assess
from app.ai_pipeline.renderer import render_page
from app.core import storage
from app.core.db import SessionLocal
from app.questions.models import Option, Question

RENDER_DPI = 200


def _make_is_corrupted(source: str):
    """Returns the predicate --source selects. 'all' matches either class;
    kept as OR (not a merge) since the two classes are already disjoint in
    practice (see corruption_detectors.py's module docstring)."""
    if source == "pua":
        return has_pua
    if source == "equation":
        return has_equation_corruption
    return lambda text: has_pua(text) or has_equation_corruption(text)


def _preview(s: str, n: int = 90) -> str:
    one = " ".join((s or "").split())
    return (one[:n] + "…") if len(one) > n else one


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="persist guard-passing recoveries (default: dry run)")
    ap.add_argument("--sample", type=int, default=15, help="dry-run: rows to preview")
    ap.add_argument(
        "--source", choices=["pua", "equation", "all"], default="pua",
        help="which corruption class to recover: 'pua' (default, original behavior), "
             "'equation' (scripts/detect_equation_corruption.py's flagged set — dropped-symbol "
             "token salad, no PUA glyphs), or 'all' (either).",
    )
    ap.add_argument(
        "--ids", default=None,
        help="comma-separated Question.id UUIDs — scope to exactly these rows (question_number alone "
             "is not unique across papers). Lets a reviewer hand-pick which guard-passing rows from a "
             "prior dry run to actually --apply, after rejecting others found unsafe on manual review "
             "(e.g. a duplicate-row content-loss case the automated guard doesn't catch).",
    )
    ap.add_argument(
        "--dpi", type=int, default=RENDER_DPI,
        help=f"page render resolution for this run (default: {RENDER_DPI}). A denser page that "
             "consistently returns 0 questions from vision may need a higher DPI to read clearly.",
    )
    ap.add_argument(
        "--model", default=None,
        help="move this Gemini model to the FRONT of the extraction fallback chain for this run only "
             "(e.g. gemini-3.6-flash). The live ingestion pipeline's default order (flash-lite first, "
             "to conserve free-tier per-model quota — see config.py) is NOT changed; this only mutates "
             "the in-process cached Settings for this script's process. Useful because a page returning "
             "a valid-but-empty question list is not a 429 and never triggers the existing quota-based "
             "fallback/key-rotation — only a stronger model up front actually helps that failure mode.",
    )
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    if args.model:
        from app.core.config import get_settings as _get_settings

        settings = _get_settings()
        settings.gemini_extraction_models = [args.model] + [
            m for m in settings.gemini_extraction_models if m != args.model
        ]
        print(f"model chain for this run: {settings.gemini_extraction_models}")

    is_corrupted = _make_is_corrupted(args.source)

    db = SessionLocal()
    try:
        query = db.query(Question).options(selectinload(Question.options)).filter(Question.is_retired.is_(False))
        if args.ids:
            query = query.filter(Question.id.in_([x.strip() for x in args.ids.split(",")]))
        rows = query.all()
        affected = [
            q for q in rows
            if is_corrupted(q.stem_text or "") or any(is_corrupted(o.content or "") for o in q.options)
        ]
        if not affected:
            print(f"No corrupted ({args.source}) stems/options found — nothing to do.")
            return 0

        unlocatable = [q for q in affected if q.source_document_id is None or q.source_page_number is None]
        for q in unlocatable:
            print(f"WARN: Q{q.question_number} ({q.id}) has no source_document_id/source_page_number — skipped.")
        affected = [q for q in affected if q not in unlocatable]

        pages_needed: dict[object, set[int]] = {}
        for q in affected:
            pages_needed.setdefault(q.source_document_id, set()).add(q.source_page_number)

        print(f"affected questions: {len(affected)}")
        print(f"documents to read:  {len(pages_needed)}")
        print(f"pages to render:    {sum(len(v) for v in pages_needed.values())}")

        # --- render + vision-call only the pages actually needed ---
        extracted_by_doc_page: dict[tuple[object, int], dict[int, object]] = {}
        models_used: set[str] = set()
        for doc_id, pages in pages_needed.items():
            key = f"source_documents/{doc_id}/original.pdf"
            print(f"\nFetching {key} ({len(pages)} page(s) needed)")
            pdf_bytes = storage.get_bytes(key)
            for p in sorted(pages):
                png = render_page(pdf_bytes, p, dpi=args.dpi).png_bytes
                try:
                    page_ext, model = extract_page(png, p)
                except RuntimeError as exc:
                    # Real, live finding: a page can deterministically fail
                    # extract_page (every model/key in the fallback chain
                    # exhausted or unable to parse this specific page) rather
                    # than raising once and succeeding on a bare retry —
                    # confirmed by reproducing the identical failure twice in
                    # a row on the same page. Skipping just this page (its
                    # affected questions fall through to the existing "vision
                    # did not return this question number" rejection) keeps
                    # the whole run — and everything already extracted —
                    # from being thrown away over one stubborn page.
                    print(f"  page {p}: FAILED ({exc}) — skipping this page, its questions stay flagged", flush=True)
                    continue
                # Real, live finding: ~31% of pages came back with a valid
                # but EMPTY question list on the first call despite the DB
                # confirming real content there — the model returning nothing
                # isn't an error extract_page raises on, so nothing retried
                # it. One retry recovers the large majority (same transient
                # pattern already seen with the explanations vision-recovery
                # script's raised failures).
                if not page_ext.questions:
                    print(f"  page {p}: 0 question(s) via {model} — retrying once", flush=True)
                    try:
                        page_ext, model = extract_page(png, p)
                    except RuntimeError as exc:
                        print(f"  page {p}: retry FAILED ({exc}) — skipping this page", flush=True)
                        continue
                models_used.add(model)
                extracted_by_doc_page[(doc_id, p)] = {
                    eq.source_question_number: eq for eq in page_ext.questions
                }
                print(f"  page {p}: {len(page_ext.questions)} question(s) via {model}", flush=True)
        print(f"models used: {sorted(models_used)}")

        # --- build the diff / plan ---
        # plan entries: (question, new_stem_or_None, option_updates, ok, reason)
        plan: list[tuple[Question, str | None, list[tuple[Option, str]], bool, str]] = []
        for q in affected:
            lookup = extracted_by_doc_page.get((q.source_document_id, q.source_page_number), {})
            eq = lookup.get(q.question_number)
            if eq is None:
                plan.append((q, None, [], False, "vision did not return this question number on its recorded page"))
                continue
            if len(eq.options) != len(q.options):
                plan.append((
                    q, None, [], False,
                    f"option count mismatch: stored {len(q.options)}, vision found {len(eq.options)}",
                ))
                continue
            if eq.structured_data:
                # Real content-loss bug caught in dry-run review: pdf_ingest
                # and local_extraction never populate a structured_data
                # column — a match_following question's List-I/List-II
                # content lives ONLY inside stem_text (however garbled) on
                # these rows. The extraction prompt tells the vision model to
                # move that content OUT of stem_text and into
                # structured_data instead, which this script has nowhere to
                # write. Applying eq.stem_text here would silently replace a
                # garbled-but-complete stem with a clean-but-INCOMPLETE one.
                # Reject rather than guess at a merge format.
                plan.append((
                    q, None, [], False,
                    "vision moved content into structured_data (e.g. a match_following list), "
                    "which this recovery does not merge back into stem_text — needs manual review",
                ))
                continue

            combined = eq.stem_text + " " + " ".join(o.content for o in eq.options)
            tq = assess(combined)
            if not tq.trusted:
                plan.append((q, None, [], False, "still fails text_quality.assess (" + "; ".join(tq.reasons) + ")"))
                continue

            new_stem = eq.stem_text if is_corrupted(q.stem_text or "") else None
            old_sorted = sorted(q.options, key=lambda o: o.order_index)
            new_sorted = sorted(eq.options, key=lambda o: o.order_index)
            option_updates = [
                (old_opt, new_opt.content)
                for old_opt, new_opt in zip(old_sorted, new_sorted)
                if is_corrupted(old_opt.content or "")
            ]
            plan.append((q, new_stem, option_updates, True, "ok"))

        passing = [p for p in plan if p[3]]
        failing = [p for p in plan if not p[3]]

        print(f"\n{'='*78}\nDIFF  ({len(passing)} pass guard, {len(failing)} fail)\n{'='*78}")
        shown = 0
        for q, new_stem, opt_updates, ok, reason in plan:
            if ok and shown >= args.sample and not args.apply:
                continue
            print(f"\n--- Q{q.question_number}  {q.subject}  [{'ACCEPT' if ok else 'REJECT: ' + reason}]")
            if new_stem is not None:
                print(f"    STEM OLD: {_preview(q.stem_text)}")
                print(f"    STEM NEW: {_preview(new_stem)}")
            for old_opt, new_content in opt_updates:
                print(f"    OPT[{old_opt.order_index}] OLD: {_preview(old_opt.content)}")
                print(f"    OPT[{old_opt.order_index}] NEW: {_preview(new_content)}")
            if ok:
                shown += 1

        if not args.apply:
            print(
                f"\nDRY RUN — no writes. {len(passing)}/{len(affected)} would be updated on --apply; "
                f"{len(failing)} rejected -> stay flagged."
            )
            return 0

        written_stems = 0
        written_options = 0
        for q, new_stem, opt_updates, ok, reason in passing:
            if new_stem is not None:
                db.execute(update(Question).where(Question.id == q.id).values(stem_text=new_stem))
                written_stems += 1
            for old_opt, new_content in opt_updates:
                db.execute(update(Option).where(Option.id == old_opt.id).values(content=new_content))
                written_options += 1
        db.commit()
        print(
            f"\nAPPLIED — vision-recovered {written_stems} stem(s) and {written_options} option(s). "
            "is_correct, status, confidence_score, subject, question_type unchanged."
        )
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
