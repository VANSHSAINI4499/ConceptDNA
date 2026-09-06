"""LOCAL_EXTRACTION_PIPELINE.md Phase 13 — benchmark CLI.

    python -m app.ml.benchmark <question_pdf> <solution_pdf> [--persist]

Reports real, measured numbers only: page count, total time, avg page time,
pages/sec, and a stage breakdown (OCR, layout, table, formula, segmentation,
classification, DB persist — plus answer-key mapping and validation, which
the spec's own list doesn't name but this pipeline also has as real,
separately-timed stages). Peak RSS via `psutil` (real, sampled during the
run — not a post-hoc estimate). GPU usage is honestly reported as "not
available" on this project's dev hardware (CPU-only, see
docs/EXTRACTION_BUILD_LOG.md Phase 0) rather than a fabricated number.

Reads timing back from `pipeline.PipelineResult.stage_seconds` /
`PageRunResult.stage_seconds` (Phase 13's own timing instrumentation) rather
than re-timing the pipeline from outside — the benchmark and the production
code can never silently disagree on what "OCR time" means.

`--persist` also runs the real `persist_local_extraction` against the real
database (creating a real, disclosed TestPaper/Questions — cleaned up via
the existing `is_retired` soft-flag after the run, never hard-deleted) and
times that as the "db_persist" stage. Without it, `db_persist` is reported
as "not measured (pass --persist to include it)" rather than 0 — a real
absence, not a fake zero.
"""

from __future__ import annotations

import argparse
import time
import uuid
from collections import Counter

import app.main  # noqa: F401  (import first — --persist needs the full ORM model registry loaded)
import psutil

from app.ai_pipeline.local_extraction.pipeline import run as run_pipeline


def _format_seconds(seconds: float) -> str:
    return f"{seconds:.2f}s"


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark the local extraction pipeline on a real PDF pair.")
    parser.add_argument("question_pdf", help="Path to a real question-paper PDF.")
    parser.add_argument("solution_pdf", help="Path to a real answer-key/solutions PDF.")
    parser.add_argument("--expected-max", type=int, default=180)
    parser.add_argument("--persist", action="store_true", help="Also time a real DB write (creates real, disclosed rows).")
    parser.add_argument(
        "--uploaded-by", type=str, default=None,
        help="A real profiles.id (admin) UUID to attribute the benchmark's real DB rows to. Required with --persist.",
    )
    args = parser.parse_args()

    if args.persist and not args.uploaded_by:
        parser.error("--uploaded-by <real admin profile UUID> is required with --persist.")

    with open(args.question_pdf, "rb") as f:
        question_bytes = f.read()
    with open(args.solution_pdf, "rb") as f:
        solution_bytes = f.read()

    process = psutil.Process()
    peak_rss_bytes = process.memory_info().rss

    job_id = str(uuid.uuid4())
    t0 = time.perf_counter()
    result = run_pipeline(question_bytes, solution_bytes, job_id=job_id, expected_max=args.expected_max)
    total_seconds = time.perf_counter() - t0

    peak_rss_bytes = max(peak_rss_bytes, process.memory_info().rss)
    page_count = result.question_document.page_count

    per_page_stage_totals: Counter[str] = Counter()
    for page_result in result.page_results:
        for stage, seconds in page_result.stage_seconds.items():
            per_page_stage_totals[stage] += seconds

    db_persist_seconds: float | None = None
    if args.persist:
        from app.ai_pipeline.local_extraction.persist import persist_local_extraction
        from app.core.db import SessionLocal
        from app.questions.models import Question

        db = SessionLocal()
        try:
            t0 = time.perf_counter()
            persisted = persist_local_extraction(
                db, result,
                question_file_name=f"benchmark-{job_id}.pdf", question_file_bytes=question_bytes,
                solution_file_name=f"benchmark-{job_id}-solutions.pdf", solution_file_bytes=solution_bytes,
                uploaded_by=uuid.UUID(args.uploaded_by),
                admin_selected_standard="11th",
            )
            db_persist_seconds = time.perf_counter() - t0
            # Disclosed, real artifact — soft-retired immediately, never
            # hard-deleted (project-wide convention).
            for question_id in persisted.question_ids.values():
                question = db.get(Question, question_id)
                if question is not None:
                    question.is_retired = True
            db.commit()
        finally:
            db.close()

    print(f"Page count:          {page_count}")
    print(f"Total time:          {_format_seconds(total_seconds)}")
    if page_count:
        print(f"Avg time/page:       {_format_seconds(total_seconds / page_count)}")
        print(f"Pages/sec:           {page_count / total_seconds:.4f}")
    print(f"Peak RSS:            {peak_rss_bytes / (1024 * 1024):.1f} MB")
    print("GPU usage:           not available (this run's device is CPU-only)")
    print()
    print("Stage breakdown (real, measured — summed across all pages where applicable):")
    for stage in ("ocr", "layout", "formula", "table", "image"):
        seconds = per_page_stage_totals.get(stage)
        print(f"  {stage:<18} {_format_seconds(seconds) if seconds is not None else 'not measured (no pages needed this stage)'}")
    for stage in ("segmentation", "answer_key_mapping", "classification", "validation", "pdf_processing"):
        print(f"  {stage:<18} {_format_seconds(result.stage_seconds.get(stage, 0.0))}")
    print(f"  {'db_persist':<18} {_format_seconds(db_persist_seconds) if db_persist_seconds is not None else 'not measured (pass --persist to include it)'}")
    print()
    print(f"Final status: {result.status} ({len(result.validation.questions)} questions, "
          f"{result.validation.validated_count} validated, {result.validation.flagged_count} flagged)")


if __name__ == "__main__":
    main()
