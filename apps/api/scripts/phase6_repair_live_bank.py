"""Phase 6: repair the LIVE question bank with the fixed ingestion code.

Every live (non-retired) question was ingested by older parser/detector
versions. This re-reads each live paper's original PDF with today's code and
fixes what that code now gets right, in one reviewed, reversible pass:

  reparse_tail     an option carried text that isn't its own: a section
                   title ("... Structure of Atom") or a whole swallowed next
                   question. Replaced with today's parse (no AI).
  reparse_content  a question holding another question's text (live case:
                   0fc2e53b Q5 held a fragment of Q71's match list after
                   "5.6 L of O2" was read as question 5). Replaced with
                   today's parse (no AI).
  vision           garbled equation text (stem/options), re-read by vision
                   with every ingestion guard (vision_recovery.py).
  insert           questions the old parser never created at all. Inserted
                   as pending_review, never approved.
  figure           the question's own figure, cropped from the PDF.
  explanation      a narrow LaTeX fix for an explanation KaTeX rejects.

Only a field still holding its ORIGINAL ingested text is ever touched: a
field an admin or an earlier repair already changed (it no longer equals
the text layer) is left alone, even if today's code reads it differently.
Answers (is_correct), status, subject, chapter and explanations other than
the LaTeX fix are never changed.

Two steps, so what gets written is exactly what was reviewed:

    python -m scripts.phase6_repair_live_bank --plan-out plan.json
        Read-only (vision calls happen here). Writes the full plan.
    python -m scripts.phase6_repair_live_bank --apply plan.json --backup-out backup.json
        Writes. No AI calls. Refuses any change whose current DB value no
        longer matches the plan's "old" value. Backs up every touched
        question (with options) to --backup-out AND to storage first.

Re-running the plan step after an apply finds nothing left to do.
"""

import argparse
import datetime
import json
import re
import sys
import uuid
from collections import defaultdict
from difflib import SequenceMatcher
from types import SimpleNamespace

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.ai_pipeline.local_extraction.text_normalizer import normalize_text
from app.ai_pipeline.pdf_ingest.content_quality import content_corruption_reasons, field_corruption
from app.ai_pipeline.pdf_ingest.figures import QuestionFigure, find_question_figures, render_figure
from app.ai_pipeline.pdf_ingest.ingest import UploadedFile, run_ingestion
from app.ai_pipeline.pdf_ingest.ingestion_job_service import SUBJECT_FIXED_RANGE_FALLBACK
from app.ai_pipeline.pdf_ingest.mapping import MappedOption, MappedQuestion
from app.ai_pipeline.pdf_ingest.persistence import build_question_rows
from app.ai_pipeline.pdf_ingest.pipeline import _all_pages_text
from app.ai_pipeline.pdf_ingest.question_parser import ParsedOption, ParsedQuestion, parse_questions
from app.ai_pipeline.pdf_ingest.section_titles import cover_topics, strip_section_titles
from app.ai_pipeline.pdf_ingest.vision_recovery import default_page_reader, recover_corrupted_questions
from app.core import storage
from app.core.config import get_settings
from app.core.db import SessionLocal
import app.questions.ingestion_models  # noqa: F401 — registers "uploads", which Question.upload_id references
from app.questions.models import Option, Question
from app.questions.source_document_models import SourceDocument, TestPaper

PLAN_VERSION = 1


def _flat(s: str | None) -> str:
    return " ".join((s or "").split())


def _canon(s: str) -> str:
    return re.sub(r"[^0-9a-z]", "", re.sub(r"\\[a-zA-Z]+", "", s.lower()))


def _stored_form(raw: str) -> str:
    """What ingestion would have stored for this raw text-layer string."""
    return _flat(normalize_text(raw))


def _fields(stem: str | None, options: list) -> list[tuple[str, str]]:
    return [("stem", stem or "")] + [(f"option:{o.order_index}", o.content or "") for o in sorted(options, key=lambda o: o.order_index)]


# --- explanation fix -------------------------------------------------------
# \ddot (and other accents) can't be used inside \text{}; KaTeX rejects the
# whole expression. ":\ddot{F}:" in text mode -> the same thing in math mode.
_TEXT_ACCENT_RE = re.compile(r"\\text\{:\\(ddot|dot|bar)\{([A-Za-z]{1,3})\}:\}")


def _fix_explanation(text: str) -> str:
    return _TEXT_ACCENT_RE.sub(lambda m: rf":\{m.group(1)}{{\text{{{m.group(2)}}}}}:", text)


# --- plan --------------------------------------------------------------------

def build_plan(db, *, use_vision: bool) -> dict:
    live = (
        db.execute(
            select(Question).options(selectinload(Question.options)).where(Question.is_retired.is_(False))
        )
        .scalars()
        .all()
    )
    by_doc: dict[uuid.UUID, dict[int, Question]] = defaultdict(dict)
    for q in live:
        if q.source_document_id is not None and q.question_number is not None:
            by_doc[q.source_document_id][q.question_number] = q

    changes: list[dict] = []
    inserts: list[dict] = []
    unrecovered: list[dict] = []

    for doc_id, questions in by_doc.items():
        pdf = storage.get_bytes(f"source_documents/{doc_id}/original.pdf")
        pages = _all_pages_text(pdf)
        pages, _ = strip_section_titles(pages, cover_topics(pages[0][1]))
        parsed = {p.question_number: p for p in parse_questions(pages, expected_max=200)}

        # --- inserts: numbers today's parser finds that were never created at all
        missing = sorted(n for n in parsed if n not in questions)
        any_state = set(
            db.execute(select(Question.question_number).where(Question.source_document_id == doc_id)).scalars()
        )
        missing = [n for n in missing if n not in any_state]
        mapped_missing: dict[int, MappedQuestion] = {}
        validation_missing: dict[int, object] = {}
        if missing:
            paper = db.execute(select(TestPaper).where(TestPaper.source_question_document_id == doc_id)).scalar_one()
            s_doc = db.get(SourceDocument, paper.source_solution_document_id)
            q_doc = db.get(SourceDocument, doc_id)
            run = run_ingestion(
                UploadedFile(q_doc.file_name, pdf),
                UploadedFile(s_doc.file_name, storage.get_bytes(f"source_documents/{s_doc.id}/original.pdf")),
                admin_selected_standard=paper.standard,
                subject_fixed_range_fallback=SUBJECT_FIXED_RANGE_FALLBACK,
            )
            for mq in run.mapping.questions:
                if mq.question_number in missing and mq.source_page:
                    mapped_missing[mq.question_number] = mq
            if run.validation:
                validation_missing = {o.question_number: o for o in run.validation.outcomes if o.question_number in missing}

        # --- structural fixes (no AI): stored field vs today's parse
        current: dict[int, dict[str, str]] = {}  # field values after structural fixes, for the vision step
        for n, q in questions.items():
            values = dict(_fields(q.stem_text, q.options))
            current[n] = values
            p = parsed.get(n)
            if p is None or len(p.options) != len(q.options):
                continue
            today = dict([("stem", _stored_form(p.stem_text))] + [(f"option:{o.order_index}", _stored_form(o.text)) for o in p.options])
            if (
                SequenceMatcher(None, _canon(values["stem"]), _canon(today["stem"])).ratio() < 0.3
                and "\\" not in values["stem"] and "$" not in values["stem"]
                and all(_canon(values[k]) != _canon(today[k]) for k in values if k.startswith("option:"))
            ):
                for k, old in values.items():
                    changes.append(dict(kind="reparse_content", question_id=str(q.id), doc=str(doc_id), n=n, field=k, old=old, new=today[k]))
                    values[k] = today[k]
                continue
            for k, old in list(values.items()):
                if _flat(old) != today[k] and _flat(old).startswith(today[k]) and today[k]:
                    changes.append(dict(kind="reparse_tail", question_id=str(q.id), doc=str(doc_id), n=n, field=k, old=old, new=today[k]))
                    values[k] = today[k]

        # --- vision: fields still holding their original ingested text that
        # today's detectors call corrupted (raw text, so line-break-based
        # fragmentation is visible), plus stored text the gate flags.
        eligible: dict[int, set[str]] = {}
        to_recover: list[ParsedQuestion] = []
        for n, values in current.items():
            p = parsed.get(n)
            if p is None or len(p.options) != len(values) - 1:
                continue
            raw = dict([("stem", p.stem_text)] + [(f"option:{o.order_index}", o.text) for o in p.options])
            original = {k for k in values if _flat(values[k]) == _stored_form(raw[k])}
            stored_bad = bool(content_corruption_reasons(values["stem"], [(int(k.split(":")[1]), v) for k, v in values.items() if k != "stem"]))
            if original and (stored_bad or any(field_corruption(raw[k]) for k in original)):
                eligible[n] = original
                to_recover.append(p)
        for n, mq in mapped_missing.items():
            to_recover.append(parsed[n])
        recovered_by_n: dict[int, ParsedQuestion] = {}
        if to_recover and use_vision:
            out, _summary = recover_corrupted_questions(
                to_recover, pdf, read_page=default_page_reader, dpi=get_settings().vision_recovery_dpi
            )
            for pq in out:
                if pq.content_source == "vision_recovered":
                    recovered_by_n[pq.question_number] = pq
                elif pq.question_number in eligible or pq.question_number in mapped_missing:
                    flagged = content_corruption_reasons(pq.stem_text, [(o.order_index, o.text) for o in pq.options])
                    if flagged:
                        q = questions.get(pq.question_number)
                        unrecovered.append(dict(
                            doc=str(doc_id), n=pq.question_number,
                            question_id=str(q.id) if q else None, status=q.status if q else "pending_review (new)",
                            reasons=pq.review_reasons[-3:],
                        ))
        for n, fields in eligible.items():
            pq = recovered_by_n.get(n)
            if pq is None:
                continue
            new = dict([("stem", _flat(normalize_text(pq.stem_text)))] + [(f"option:{o.order_index}", _flat(normalize_text(o.text))) for o in pq.options])
            q = questions[n]
            for k in sorted(fields):
                if new[k] != _flat(current[n][k]):
                    changes.append(dict(kind="vision", question_id=str(q.id), doc=str(doc_id), n=n, field=k, old=current[n][k], new=new[k]))

        # --- inserts (plan carries everything needed to build the row)
        for n, mq in mapped_missing.items():
            pq = recovered_by_n.get(n)
            stem = pq.stem_text if pq else mq.stem_text
            texts = {o.order_index: o.text for o in pq.options} if pq else {o.order_index: o.text for o in mq.options}
            v = validation_missing.get(n)
            inserts.append(dict(
                doc=str(doc_id), n=n,
                mapped=dict(
                    question_number=n, standard=mq.standard, subject=mq.subject, subject_source=mq.subject_source,
                    stem_text=stem,
                    options=[dict(order_index=o.order_index, text=texts[o.order_index], is_correct=o.is_correct) for o in mq.options],
                    explanation_text=mq.explanation_text, source_page=mq.source_page,
                    answer_mapping_confidence=mq.answer_mapping_confidence,
                    needs_review=True,  # always reviewed by an admin before any student sees it
                    review_reasons=mq.review_reasons + ["inserted by Phase 6 repair: missed by the earlier parser"],
                    explanation_quality=mq.explanation_quality,
                    content_source="vision_recovered" if pq else mq.content_source,
                ),
                validation=dict(
                    fingerprint=v.fingerprint, validation_status=v.validation_status, checks_failed=v.checks_failed,
                    reasons=v.reasons, is_duplicate=v.is_duplicate, duplicate_of=v.duplicate_of,
                ) if v else None,
            ))

        # --- figures (for existing questions and inserts)
        qbp: dict[int, set[int]] = defaultdict(set)
        for p in parsed.values():
            qbp[p.source_page].add(p.question_number)
        for fig in find_question_figures(pdf, dict(qbp)):
            key = f"source_documents/{doc_id}/figures/q-{fig.question_number:03d}.png"
            q = questions.get(fig.question_number)
            if q is not None:
                extra = q.extra or {}
                if extra.get("figure_image_key") or extra.get("crop_source") in ("manual", "embedded"):
                    continue  # never override a figure an admin already set
                changes.append(dict(kind="figure", question_id=str(q.id), doc=str(doc_id), n=fig.question_number,
                                    field="figure_image_key", old=None, new=key,
                                    page=fig.page_number, rects=[list(r) for r in fig.rects]))
            else:
                for ins in inserts:
                    if ins["doc"] == str(doc_id) and ins["n"] == fig.question_number:
                        ins["figure"] = dict(key=key, page=fig.page_number, rects=[list(r) for r in fig.rects])

        # --- explanation LaTeX fix
        for n, q in questions.items():
            expl = ((q.extra or {}).get("answer_key") or {}).get("explanation")
            if expl and _TEXT_ACCENT_RE.search(expl):
                changes.append(dict(kind="explanation", question_id=str(q.id), doc=str(doc_id), n=n,
                                    field="answer_key.explanation", old=expl, new=_fix_explanation(expl)))

    return dict(version=PLAN_VERSION, created_at=datetime.datetime.now(datetime.UTC).isoformat(),
                changes=changes, inserts=inserts, unrecovered=unrecovered)


# --- apply -------------------------------------------------------------------

def _current_value(q: Question, field: str):
    if field == "stem":
        return q.stem_text or ""
    if field.startswith("option:"):
        idx = int(field.split(":")[1])
        return next(o.content for o in q.options if o.order_index == idx)
    if field == "figure_image_key":
        return (q.extra or {}).get("figure_image_key")
    if field == "answer_key.explanation":
        return ((q.extra or {}).get("answer_key") or {}).get("explanation")
    raise ValueError(field)


def _snapshot(q: Question) -> dict:
    return dict(
        id=str(q.id), status=q.status, stem_text=q.stem_text, metadata=q.extra,
        structured_content=q.structured_content, question_type=q.question_type,
        options=[dict(id=str(o.id), order_index=o.order_index, content=o.content, is_correct=o.is_correct)
                 for o in sorted(q.options, key=lambda o: o.order_index)],
    )


def apply_plan(db, plan: dict, backup_out: str) -> None:
    if plan.get("version") != PLAN_VERSION:
        raise SystemExit("plan version mismatch — rebuild the plan")
    ids = sorted({c["question_id"] for c in plan["changes"]})
    questions = {
        str(q.id): q
        for q in db.execute(select(Question).options(selectinload(Question.options)).where(Question.id.in_(ids))).scalars()
    }
    if len(questions) != len(ids):
        raise SystemExit("some planned questions no longer exist — rebuild the plan")

    # A field can have a chain of changes (reparse_tail then vision on the
    # same option): only the FIRST one's "old" is the database value; each
    # later one's "old" must be the previous change's "new".
    stale = []
    last: dict[tuple[str, str], str] = {}
    for c in plan["changes"]:
        k = (c["question_id"], c["field"])
        expected = last[k] if k in last else _current_value(questions[c["question_id"]], c["field"])
        if _flat(expected or "") != _flat(c["old"] or ""):
            stale.append(c)
        last[k] = c["new"]
    if stale:
        for c in stale[:10]:
            print(f"STALE: {c['doc'][:8]} Q{c['n']} {c['field']}")
        raise SystemExit(f"{len(stale)} planned change(s) no longer match the database — rebuild the plan. Nothing written.")
    for ins in plan["inserts"]:
        exists = db.execute(select(Question.id).where(
            Question.source_document_id == uuid.UUID(ins["doc"]), Question.question_number == ins["n"])).first()
        if exists:
            raise SystemExit(f"Q{ins['n']} of {ins['doc'][:8]} already exists — rebuild the plan. Nothing written.")

    stamp = datetime.datetime.now(datetime.UTC).strftime("%Y%m%dT%H%M%SZ")
    backup = dict(created_at=stamp, plan_created_at=plan["created_at"], questions=[_snapshot(q) for q in questions.values()])
    blob = json.dumps(backup, ensure_ascii=False, default=str).encode("utf-8")
    with open(backup_out, "wb") as fh:
        fh.write(blob)
    storage.put_bytes(f"backups/phase6/{stamp}-before.json", blob, "application/json")
    print(f"backup: {len(backup['questions'])} question(s) -> {backup_out} and storage backups/phase6/{stamp}-before.json")

    # Figures first: storage uploads are idempotent (fixed keys), so a
    # failure after this point leaves nothing referencing a missing file.
    pdf_cache: dict[str, bytes] = {}

    def pdf(doc: str) -> bytes:
        if doc not in pdf_cache:
            pdf_cache[doc] = storage.get_bytes(f"source_documents/{doc}/original.pdf")
        return pdf_cache[doc]

    def upload_figure(doc: str, n: int, key: str, page: int, rects: list) -> None:
        fig = QuestionFigure(question_number=n, page_number=page, rects=tuple(tuple(r) for r in rects))
        storage.put_bytes(key, render_figure(pdf(doc), fig), "image/png")

    for c in plan["changes"]:
        if c["kind"] == "figure":
            upload_figure(c["doc"], c["n"], c["new"], c["page"], c["rects"])
    for ins in plan["inserts"]:
        if ins.get("figure"):
            f = ins["figure"]
            upload_figure(ins["doc"], ins["n"], f["key"], f["page"], f["rects"])

    now = datetime.datetime.now(datetime.UTC).isoformat()
    by_question: dict[str, list[dict]] = defaultdict(list)
    for c in plan["changes"]:
        by_question[c["question_id"]].append(c)
    for qid, cs in by_question.items():
        q = questions[qid]
        extra = dict(q.extra or {})
        for c in cs:
            if c["field"] == "stem":
                q.stem_text = c["new"]
            elif c["field"].startswith("option:"):
                idx = int(c["field"].split(":")[1])
                next(o for o in q.options if o.order_index == idx).content = c["new"]
            elif c["field"] == "figure_image_key":
                extra["figure_image_key"] = c["new"]
            elif c["field"] == "answer_key.explanation":
                extra["answer_key"] = {**(extra.get("answer_key") or {}), "explanation": c["new"]}
        if any(c["kind"] == "vision" for c in cs):
            extra["pdf_ingest"] = {**(extra.get("pdf_ingest") or {}), "content_source": "vision_recovered"}
        extra["repairs"] = [*(extra.get("repairs") or []), dict(
            phase="6", at=now, backup=f"backups/phase6/{stamp}-before.json",
            changes=sorted({f"{c['kind']}:{c['field']}" for c in cs}),
        )]
        q.extra = extra

    page_keys: dict[tuple[str, int], str] = {}
    for ins in plan["inserts"]:
        m = ins["mapped"]
        mq = MappedQuestion(**{**m, "options": [MappedOption(**o) for o in m["options"]]})
        key = f"source_documents/{ins['doc']}/pages/page-{mq.source_page:04d}.png"
        page_keys[(ins["doc"], mq.source_page)] = key
        question, options = build_question_rows(
            mq,
            document_id=uuid.UUID(ins["doc"]),
            page_key=key,
            validation_outcome=SimpleNamespace(**ins["validation"]) if ins["validation"] else None,
            figure_key=(ins.get("figure") or {}).get("key"),
        )
        question.extra = {**question.extra, "repairs": [dict(phase="6", at=now, changes=["insert"])]}
        db.add(question)
        db.flush()
        for o in options:
            db.add(o)

    # Every inserted question reuses a page image ingestion already stored
    # for that page (each sits on a page with other questions); verify
    # rather than assume.
    for (doc, page), key in page_keys.items():
        storage.get_bytes(key)

    db.commit()
    print(f"applied: {len(plan['changes'])} change(s) on {len(by_question)} question(s), {len(plan['inserts'])} insert(s)")


def _summarise(plan: dict) -> None:
    from collections import Counter

    print("changes by kind:", dict(Counter(c["kind"] for c in plan["changes"])))
    print("questions touched:", len({c["question_id"] for c in plan["changes"]}))
    print("inserts:", [(i["doc"][:8], i["n"]) for i in plan["inserts"]])
    print("unrecovered (still garbled, need manual review):", len(plan["unrecovered"]))
    for u in plan["unrecovered"]:
        print(f"   {u['doc'][:8]} Q{u['n']} [{u['status']}] {u['reasons'][-1] if u['reasons'] else ''}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan-out", help="build the plan (read-only) and write it here")
    ap.add_argument("--no-vision", action="store_true", help="plan without vision calls (structural/figure/insert only)")
    ap.add_argument("--apply", help="apply this reviewed plan file")
    ap.add_argument("--backup-out", help="local backup file (required with --apply)")
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    db = SessionLocal()
    try:
        if args.apply:
            if not args.backup_out:
                raise SystemExit("--backup-out is required with --apply")
            plan = json.load(open(args.apply, encoding="utf-8"))
            _summarise(plan)
            apply_plan(db, plan, args.backup_out)
        elif args.plan_out:
            plan = build_plan(db, use_vision=not args.no_vision)
            with open(args.plan_out, "w", encoding="utf-8") as fh:
                json.dump(plan, fh, ensure_ascii=False, indent=1)
            _summarise(plan)
            print(f"plan written to {args.plan_out} — nothing changed in the database")
        else:
            ap.error("give --plan-out or --apply")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
