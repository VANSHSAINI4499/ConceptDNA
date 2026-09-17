"""Classify pdf_ingest questions — chapter / topic / difficulty /
estimated_time — WITHOUT touching subject or confidence_score.

Why a dedicated path (not classification_service.run_classification_job):
  1. select_unclassified gates on `subject IS NULL`; pdf_ingest questions
     always have a subject (from the answer-key headers), so the normal
     job selects none of them. Here the "unclassified" marker is
     `chapter IS NULL`.
  2. _apply_classification OVERWRITES subject with the model's guess and
     recomputes confidence_score via compute_overall_confidence(extraction,
     classification, validation, answer_key). For pdf_ingest three of those
     four inputs are NULL, so the overall would collapse to just the
     classification confidence, discarding the answer-mapping/verification
     derived score. This path leaves subject and confidence_score exactly
     as they are; a model subject that disagrees with the stored one is
     only logged.

bloom_taxonomy / ncert_mapping are NOT set — QuestionClassification does
not produce them (they need a prompt+schema extension). They stay NULL.

Real Gemini calls (reasoning chain), ~$0.001-0.003 each.

    python -m scripts.classify_pdf_ingest --limit 8            # dry run on 8, no writes
    python -m scripts.classify_pdf_ingest --apply             # classify + persist all remaining
    python -m scripts.classify_pdf_ingest --apply --limit 8   # persist just 8
"""

import argparse
import sys
from datetime import datetime, timezone

import app.questions.ingestion_models  # noqa: F401
import app.questions.source_document_models  # noqa: F401

from app.ai_pipeline.chapter_normalizer import normalize_chapter
from app.ai_pipeline.topic_normalizer import normalize_topic
from app.ai_pipeline.classifier import classify_question
from app.ai_pipeline.extractor import read_declared_topics
from app.ai_pipeline.renderer import extract_text_layer
from app.core import storage
from app.core.config import get_settings
from app.core.parallel import run_concurrent
from app.core.db import SessionLocal
from app.questions.models import Question
from app.questions.source_document_models import SourceDocument, TestPaper


def _declared_topics(db, source_doc_id) -> str | None:
    try:
        tp = db.query(TestPaper).filter(TestPaper.source_question_document_id == source_doc_id).one_or_none()
        if tp is None:
            return None
        pdf = storage.get_bytes(f"source_documents/{source_doc_id}/original.pdf")
        return read_declared_topics(extract_text_layer(pdf, 1))
    except Exception:
        return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--qnums", default=None, help="comma-separated question_numbers to classify (overrides --limit)")
    ap.add_argument(
        "--source-doc-id", default=None,
        help="scope to one test paper's question_document_id — required once more than one pdf_ingest "
             "batch exists, since question_number alone is not unique across papers",
    )
    ap.add_argument("--models", default="gemini-3.6-flash,gemini-flash-latest",
                    help="short reasoning chain for THIS run only — kept short on purpose so a 429 on the "
                         "current key exhausts the chain fast and GeminiKeyPool rotates to the next API key "
                         "immediately instead of grinding one key")
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    settings = get_settings()
    # Aggressive key rotation: with a 1-2 model chain, the first 429 on a key
    # ends its chain -> pool.advance() -> next key retries the same short
    # chain. A fresh process = a fresh GeminiKeyPool starting at key #0, so
    # all 4 keys' quota gets used.
    chain = [m.strip() for m in args.models.split(",") if m.strip()]
    settings.gemini_reasoning_models = chain
    print(f"reasoning chain (this run): {chain}   | keys available: {len(settings.effective_gemini_api_keys())}")
    db = SessionLocal()
    try:
        query = (
            db.query(Question)
            .filter(Question.extra["pdf_ingest"].isnot(None), Question.chapter.is_(None))
            .order_by(Question.question_number)
        )
        if args.source_doc_id:
            query = query.filter(Question.source_document_id == args.source_doc_id)
        if args.qnums:
            want = [int(x) for x in args.qnums.split(",")]
            rows = query.filter(Question.question_number.in_(want)).all()
        elif args.limit:
            rows = query.limit(args.limit).all()
        else:
            rows = query.all()
        if not rows:
            print("No pdf_ingest questions need classification (chapter already set).")
            return 0
        src_id = next(q.source_document_id for q in rows if q.source_document_id)
        topics = _declared_topics(db, src_id)
        print(f"classifying {len(rows)} pdf_ingest question(s); declared_topics hint: {bool(topics)}")

        by_id = {q.id: q for q in rows}
        metas = [
            (q.id, q.stem_text or "", [o.content for o in sorted(q.options, key=lambda o: o.order_index)],
             q.question_type, q.source_page_image_url, q.subject)
            for q in rows
        ]

        crop = {}
        for r in run_concurrent(metas, lambda m: storage.get_bytes(m[4]),
                                max_workers=settings.ai_pipeline_max_workers, max_retries=2):
            if r.ok:
                crop[r.item[0]] = r.result
            else:
                print(f"  crop fetch failed for Q{by_id[r.item[0]].question_number}: {r.error}")

        pend = [m for m in metas if m[0] in crop]

        def _do(m):
            cl, model = classify_question(crop[m[0]], m[1], m[2], m[3], topics)
            return {"cl": cl, "model": model, "stored_subject": m[5]}

        diff_tally: dict[str, int] = {}
        subj_mismatch: list[tuple[int, str, str]] = []
        chapter_unmatched: list[tuple[int, str]] = []
        topic_unmatched: list[tuple[int, str]] = []
        n = 0
        pending_commit = 0
        for r in run_concurrent(pend, _do, max_workers=settings.ai_pipeline_max_workers, max_retries=2):
            q = by_id[r.item[0]]
            if not r.ok:
                print(f"Q{q.question_number}: FAILED {type(r.error).__name__}: {r.error}", flush=True)
                continue
            cl, model = r.result["cl"], r.result["model"]
            canon_chapter, matched = normalize_chapter(cl.chapter, q.subject)
            canon_topic, topic_matched = normalize_topic(cl.topic, canon_chapter)
            if cl.subject != q.subject:
                subj_mismatch.append((q.question_number, cl.subject, q.subject))
            if not matched:
                chapter_unmatched.append((q.question_number, cl.chapter))
            if not topic_matched:
                topic_unmatched.append((q.question_number, cl.topic))
            diff_tally[cl.difficulty] = diff_tally.get(cl.difficulty, 0) + 1

            sf = "" if cl.subject == q.subject else f"  ⚠ model_subj={cl.subject!r}!=stored (KEEPING stored)"
            cf = "" if canon_chapter == cl.chapter else f"  (raw:{cl.chapter!r})"
            cf += "  ⚠NOT-canonical" if not matched else ""
            tf = "" if canon_topic == cl.topic else f"  (raw:{cl.topic!r})"
            tf += "  ⚠NOT-canonical" if not topic_matched else ""
            print(f"Q{q.question_number:<4} {q.subject:<9} d={cl.difficulty:<6} t~{cl.estimated_time_seconds:<3} "
                  f"| {canon_chapter} / {canon_topic}{cf}{tf}{sf}", flush=True)

            if args.apply:
                # pdf_ingest-scoped apply: NO subject, NO confidence_score recompute.
                q.chapter = canon_chapter
                q.topic = canon_topic
                q.difficulty = cl.difficulty
                q.estimated_time_seconds = cl.estimated_time_seconds
                q.classification_confidence = cl.model_confidence
                extra = dict(q.extra or {})
                extra["classification"] = {
                    "model": model, "model_confidence": cl.model_confidence,
                    "uncertainty_notes": cl.uncertainty_notes,
                    "model_subject": cl.subject, "model_chapter_raw": cl.chapter,
                    "model_topic_raw": cl.topic,
                    "subject_overwritten": False,
                    "note": "pdf_ingest: subject kept from answer-key headers; chapter+topic canonicalised; confidence_score not recomputed.",
                }
                q.extra = extra
                n += 1
                pending_commit += 1
                if pending_commit >= 20:
                    db.commit()
                    pending_commit = 0
                    print(f"  ... committed ({n} so far)", flush=True)

        if args.apply and pending_commit:
            db.commit()

        print(f"\n--- summary ---")
        print(f"classified: {n if args.apply else len(diff_tally)}   difficulty distribution: {diff_tally}")
        print(f"subject mismatches (stored kept): {subj_mismatch or 'none'}")
        print(f"chapters not in canonical list:   {chapter_unmatched or 'none'}")
        print(f"topics not in canonical list:     {topic_unmatched or 'none'}")
        if not args.apply:
            print("DRY RUN — nothing written.")
        else:
            print(f"APPLIED — chapter/topic/difficulty/estimated_time on {n}. "
                  "subject + confidence_score unchanged; bloom_taxonomy/ncert_mapping still NULL.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
