"""Solver Stability Test — READ-ONLY, no writes of any kind.

Runs the independent solver (app/ai_pipeline/solver.py) N times against
the SAME inputs for each question in a sample, and measures how often the
runs agree — this is the controlled experiment behind Memory.md's
solver-stability investigation (12 of 42 sample-audit questions changed
final status between two independent runs purely from solver output
variance).

Measures, per question and in aggregate:
    - option-selection agreement (the meaningful signal — which option was
      picked, not the exact wording of derived_answer)
    - derived-answer exact-string agreement (a stricter, noisier signal —
      natural-language/notation formatting varies even when the underlying
      answer doesn't)
    - confidence variation across runs
    - whether a different model in the fallback chain served each run
      (itself a source of variance this script surfaces, not eliminates —
      see app/ai_pipeline/gemini_router.py)

Does NOT call the deterministic verifier or the AI verifier — this is
solver-only, by design (item 4 of the stability-improvement brief), to
isolate solver reproducibility specifically from the rest of the pipeline.
Does NOT modify the question bank in any way — same hard Postgres
`SET TRANSACTION READ ONLY` guarantee as verification_audit.py.

    python -m scripts.solver_stability_test --question-ids-file sample_ids.txt --runs 2
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import selectinload

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from app.ai_pipeline.solver import solve_question
from app.core import storage
from app.core.config import get_settings
from app.core.db import SessionLocal
from app.core.parallel import run_concurrent
from app.questions import ingestion_models  # noqa: F401 - registers Upload for Question.upload_id FK
from app.questions.models import Question

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger("solver_stability_test")

REPO_ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class _Meta:
    id: uuid.UUID
    stem_text: str
    options: list[str]
    question_type: str
    subject: str | None
    chapter: str | None
    topic: str | None
    crop_bytes: bytes


def _to_meta(question: Question, crop_bytes: bytes) -> _Meta:
    return _Meta(
        id=question.id,
        stem_text=question.stem_text or "",
        options=[o.content for o in sorted(question.options, key=lambda o: o.order_index)],
        question_type=question.question_type,
        subject=question.subject,
        chapter=question.chapter,
        topic=question.topic,
        crop_bytes=crop_bytes,
    )


def _solve_one_run(meta: _Meta) -> dict:
    result, model = solve_question(
        meta.crop_bytes, meta.stem_text, meta.options, meta.question_type,
        meta.subject, meta.chapter, meta.topic, upload_id=None,
    )
    return {
        "selected_option_order_index": result.selected_option_order_index,
        "derived_answer": result.derived_answer,
        "confidence": result.confidence,
        "status": result.status,
        "model": model,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--question-ids-file", type=str, required=True, help="One question UUID per line.")
    parser.add_argument("--runs", type=int, default=2, help="Independent solver runs per question (default 2).")
    parser.add_argument("--output-prefix", type=str, default="solver-stability-test")
    args = parser.parse_args()

    out_md = REPO_ROOT / "docs" / f"{args.output_prefix}.md"
    out_json = REPO_ROOT / "docs" / f"{args.output_prefix}.json"

    with open(args.question_ids_file, encoding="utf-8") as f:
        question_ids = [uuid.UUID(line.strip()) for line in f if line.strip()]

    db = SessionLocal()
    db.execute(text("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY"))
    db.execute(text("SET TRANSACTION READ ONLY"))

    try:
        questions = (
            db.query(Question)
            .options(selectinload(Question.options))
            .filter(Question.id.in_(question_ids))
            .order_by(Question.id)
            .all()
        )
        logger.info("Loaded %d question(s) for %d independent run(s) each.", len(questions), args.runs)

        settings = get_settings()
        logger.info(
            "Config: temperature=%s, seed=%s, models=%s",
            settings.verification_temperature, settings.verification_seed, settings.gemini_reasoning_models,
        )

        crop_bytes_by_id: dict[uuid.UUID, bytes] = {}
        for r in run_concurrent(
            questions, lambda q: storage.get_bytes(q.source_page_image_url),
            max_workers=settings.ai_pipeline_max_workers, max_retries=2,
        ):
            if r.ok:
                crop_bytes_by_id[r.item.id] = r.result
            else:
                logger.error("Question %s: crop fetch failed: %s", r.item.id, r.error)

        metas = [_to_meta(q, crop_bytes_by_id[q.id]) for q in questions if q.id in crop_bytes_by_id]

        # N independent runs per question — each run is a completely
        # separate solve_question() call (no caching, no shared state), so
        # this is a real repeat-and-compare experiment, not a proxy.
        run_items = [(meta, run_index) for meta in metas for run_index in range(args.runs)]

        results_by_question: dict[uuid.UUID, list[dict | None]] = {m.id: [None] * args.runs for m in metas}
        for r in run_concurrent(
            run_items, lambda item: _solve_one_run(item[0]),
            max_workers=settings.ai_pipeline_max_workers, max_retries=2,
        ):
            meta, run_index = r.item
            if r.ok:
                results_by_question[meta.id][run_index] = r.result
            else:
                logger.error("Question %s run %d failed: %s", meta.id, run_index, r.error)

        by_id = {q.id: q for q in questions}
        records = []
        option_agree = 0
        answer_agree = 0
        model_agree = 0
        complete = 0
        confidence_spreads = []

        for qid, runs in results_by_question.items():
            valid_runs = [r for r in runs if r is not None]
            if len(valid_runs) < 2:
                records.append({
                    "question_id": str(qid), "subject": by_id[qid].subject, "difficulty": by_id[qid].difficulty,
                    "runs": valid_runs, "option_selection_agreement": None,
                    "derived_answer_agreement": None, "model_agreement": None, "note": "incomplete (<2 successful runs)",
                })
                continue

            complete += 1
            option_indices = {r["selected_option_order_index"] for r in valid_runs}
            answers = {r["derived_answer"].strip().lower() for r in valid_runs}
            models = {r["model"] for r in valid_runs}
            confidences = [r["confidence"] for r in valid_runs]

            opt_agree = len(option_indices) == 1
            ans_agree = len(answers) == 1
            mod_agree = len(models) == 1

            if opt_agree:
                option_agree += 1
            if ans_agree:
                answer_agree += 1
            if mod_agree:
                model_agree += 1
            confidence_spreads.append(max(confidences) - min(confidences))

            records.append({
                "question_id": str(qid), "subject": by_id[qid].subject, "difficulty": by_id[qid].difficulty,
                "runs": valid_runs,
                "option_selection_agreement": opt_agree,
                "derived_answer_agreement": ans_agree,
                "model_agreement": mod_agree,
                "confidence_spread": round(max(confidences) - min(confidences), 3),
            })

        summary = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "runs_per_question": args.runs,
            "temperature": settings.verification_temperature,
            "seed": settings.verification_seed,
            "questions_with_complete_runs": complete,
            "questions_total": len(metas),
            "option_selection_agreement_rate": round(option_agree / complete, 3) if complete else None,
            "derived_answer_agreement_rate": round(answer_agree / complete, 3) if complete else None,
            "model_agreement_rate": round(model_agree / complete, 3) if complete else None,
            "avg_confidence_spread": (
                round(sum(confidence_spreads) / len(confidence_spreads), 3) if confidence_spreads else None
            ),
        }

        out_json.write_text(json.dumps({"summary": summary, "records": records}, indent=2, default=str), encoding="utf-8")

        lines = []
        a = lines.append
        a("# ConceptDNA — Solver Stability Test\n")
        a(f"Generated: {summary['generated_at']}\n")
        a("**Read-only — no database records were modified.**\n")
        a(f"Config: temperature={summary['temperature']}, seed={summary['seed']}, "
          f"{summary['runs_per_question']} independent runs/question.\n")
        a("## Summary\n")
        a("| Metric | Value |")
        a("| --- | ---: |")
        a(f"| Questions with complete runs | {complete}/{len(metas)} |")
        a(f"| Option-selection agreement rate | {summary['option_selection_agreement_rate']} |")
        a(f"| Derived-answer (exact string) agreement rate | {summary['derived_answer_agreement_rate']} |")
        a(f"| Model-used agreement rate | {summary['model_agreement_rate']} |")
        a(f"| Avg confidence spread across runs | {summary['avg_confidence_spread']} |\n")
        a("## Disagreements (option selection differed across runs)\n")
        disagreements = [r for r in records if r.get("option_selection_agreement") is False]
        if not disagreements:
            a("_None found._\n")
        for r in disagreements:
            a(f"### Question `{r['question_id']}` ({r['subject']}, {r['difficulty']})\n")
            for i, run in enumerate(r["runs"]):
                a(f"- Run {i+1}: option {run['selected_option_order_index']} — {run['derived_answer']!r} "
                  f"(confidence {run['confidence']}, model `{run['model']}`)")
            a("")
        out_md.write_text("\n".join(lines), encoding="utf-8")

        logger.info("=" * 70)
        logger.info("STABILITY TEST COMPLETE (read-only)")
        logger.info("Option-selection agreement: %s", summary["option_selection_agreement_rate"])
        logger.info("Derived-answer agreement:   %s", summary["derived_answer_agreement_rate"])
        logger.info("Model agreement:            %s", summary["model_agreement_rate"])
        logger.info("Reports written to:\n  %s\n  %s", out_md, out_json)
        return 0
    finally:
        db.rollback()
        db.close()


if __name__ == "__main__":
    sys.exit(main())
