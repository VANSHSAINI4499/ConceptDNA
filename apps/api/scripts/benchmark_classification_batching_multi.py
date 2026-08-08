"""Large-scale, multi-paper benchmark of classification batching vs. the
unbatched path — same real-data methodology as
scripts/benchmark_classification_batching.py, extended to draw a combined
sample across SEVERAL real, already-classified papers (different
publishers/dates), and to compare difficulty/estimated_time in addition to
subject/chapter/topic, plus a same-batch cross-question-contamination check
and index-correctness accounting.

Never touches any real baseline. Creates two new throwaway uploads (one per
path) containing copies of the combined sample, left in the DB for
inspection.

    python -m scripts.benchmark_classification_batching_multi \
        --upload-ids e790b4be-ad5f-4004-826f-a32b5ea286ed,35c03646-5927-41e4-a175-74a422d749fd,f3d48096-4d28-473c-994b-e0b6d3c4f910 \
        --per-paper-limit 80 --per-bucket 3 --batch-size 5
"""

import argparse
import statistics
import sys
import uuid
from collections import Counter

from sqlalchemy import func
from sqlalchemy.orm import selectinload

from app.ai_pipeline.classification_service import run_classification_job
from app.ai_pipeline.usage_models import AiUsageEvent
from app.auth import models as auth_models  # noqa: F401 - registers Profile for Upload.uploaded_by's FK
from app.core.config import get_settings
from app.core.db import SessionLocal
from app.questions.classification_models import ClassificationJob
from app.questions.ingestion_models import Upload
from app.questions.models import Option, Question


def _pick_sample_from_paper(db, upload_id: uuid.UUID, limit: int, per_bucket: int) -> list[Question]:
    """Same stratified (subject, question_type) bucketing as
    compare_unified_vs_legacy.py's _pick_sample, applied to one paper."""
    all_q = (
        db.query(Question)
        .options(selectinload(Question.options))
        .filter(Question.upload_id == upload_id, Question.subject.isnot(None))
        .order_by(Question.source_question_number)
        .all()
    )
    counts: dict[tuple, int] = {}
    sample: list[Question] = []
    for q in all_q:
        key = (q.subject, q.question_type)
        if counts.get(key, 0) >= per_bucket:
            continue
        counts[key] = counts.get(key, 0) + 1
        sample.append(q)
        if len(sample) >= limit:
            break
    return sample


def _snapshot(q) -> dict:
    return {
        "subject": q.subject, "chapter": q.chapter, "topic": q.topic,
        "difficulty": q.difficulty, "estimated_time_seconds": q.estimated_time_seconds,
    }


def _copy_into_throwaway(db, sources: dict[uuid.UUID, Upload], sample: list[Question], label: str) -> tuple[Upload, dict]:
    """Since the sample spans multiple SOURCE uploads, the throwaway upload
    is attributed to the first source paper (uploaded_by/r2_key need a real
    row) but each copy retains its own real crop reference and a synthetic
    unique key (paper_index * 1000 + source_question_number) so numbers
    from different papers never collide when matching results back."""
    any_source = next(iter(sources.values()))
    throwaway = Upload(
        filename=f"benchmark-classification-multi-{label} ({len(sources)} source papers)",
        r2_key=any_source.r2_key,
        file_size_bytes=any_source.file_size_bytes,
        uploaded_by=any_source.uploaded_by,
        status="extracted",
    )
    db.add(throwaway)
    db.flush()

    paper_index = {upload_id: i for i, upload_id in enumerate(sources.keys())}
    key_map: dict[uuid.UUID, int] = {}
    for q in sample:
        synthetic_number = paper_index[q.upload_id] * 100_000 + (q.source_question_number or 0)
        copy = Question(
            question_type=q.question_type,
            stem_text=q.stem_text,
            source_page_image_url=q.source_page_image_url,
            upload_id=throwaway.id,
            source_page_number=q.source_page_number,
            source_question_number=synthetic_number,
            extraction_model=q.extraction_model,
            extraction_confidence=q.extraction_confidence,
        )
        db.add(copy)
        db.flush()
        for o in q.options:
            db.add(
                Option(
                    question_id=copy.id, option_type=o.option_type, content=o.content,
                    order_index=o.order_index, label=o.label, is_correct=o.is_correct,
                )
            )
        key_map[copy.id] = synthetic_number
    db.commit()
    return throwaway, key_map


def _usage_stats(db, stage: str, upload_id: uuid.UUID) -> dict:
    ok = (
        db.query(
            func.count().label("n"),
            func.avg(AiUsageEvent.input_tokens).label("avg_in"),
            func.avg(AiUsageEvent.output_tokens).label("avg_out"),
            func.avg(AiUsageEvent.response_time_ms).label("avg_ms"),
            func.sum(AiUsageEvent.estimated_cost_usd).label("total_cost"),
        )
        .filter(AiUsageEvent.stage == stage, AiUsageEvent.upload_id == upload_id, AiUsageEvent.success.is_(True))
        .one()
    )
    fail_n = (
        db.query(func.count())
        .filter(AiUsageEvent.stage == stage, AiUsageEvent.upload_id == upload_id, AiUsageEvent.success.is_(False))
        .scalar()
    )
    return {
        "successful_calls": ok.n or 0,
        "failed_attempts": fail_n or 0,
        "avg_input_tokens": float(ok.avg_in) if ok.avg_in else None,
        "avg_output_tokens": float(ok.avg_out) if ok.avg_out else None,
        "avg_latency_ms": float(ok.avg_ms) if ok.avg_ms else None,
        "total_cost_usd": float(ok.total_cost) if ok.total_cost else 0.0,
    }


def _contamination_check(db, upload_id: uuid.UUID, batch_size: int) -> list[str]:
    """Heuristic: within questions that were almost certainly in the SAME
    batch (adjacent in creation order, batch_size at a time), flag any two
    DIFFERENT-stem questions that ended up with an IDENTICAL full
    classification (subject+chapter+topic+difficulty) — a plausible sign
    one question's result leaked onto another, not proof by itself."""
    qs = db.query(Question).filter(Question.upload_id == upload_id).order_by(Question.created_at).all()
    warnings = []
    for i in range(0, len(qs), batch_size):
        chunk = qs[i:i + batch_size]
        seen: dict[tuple, list] = {}
        for q in chunk:
            key = (q.subject, q.chapter, q.topic, q.difficulty)
            seen.setdefault(key, []).append(q)
        for key, group in seen.items():
            if len(group) > 1 and len({g.stem_text for g in group}) > 1:
                warnings.append(
                    f"batch@{i}: {len(group)} questions with different stems got identical "
                    f"classification {key}: {[g.source_question_number for g in group]}"
                )
    return warnings


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--upload-ids", required=True, help="Comma-separated real upload IDs")
    parser.add_argument("--per-paper-limit", type=int, default=80)
    parser.add_argument("--per-bucket", type=int, default=3)
    parser.add_argument("--batch-size", type=int, default=5)
    args = parser.parse_args()

    upload_ids = [uuid.UUID(s.strip()) for s in args.upload_ids.split(",")]
    db = SessionLocal()
    try:
        sources: dict[uuid.UUID, Upload] = {}
        combined_sample: list[Question] = []
        for uid in upload_ids:
            source = db.get(Upload, uid)
            if source is None:
                print(f"FAIL: no such upload {uid}")
                return 1
            sources[uid] = source
            paper_sample = _pick_sample_from_paper(db, uid, args.per_paper_limit, args.per_bucket)
            print(f"{source.filename[:60]:<60} -> {len(paper_sample)} question(s)")
            combined_sample.extend(paper_sample)

        subjects = Counter(q.subject for q in combined_sample)
        types = Counter(q.question_type for q in combined_sample)
        print(f"\nCombined sample: {len(combined_sample)} questions across {len(upload_ids)} paper(s)")
        print(f"Subjects: {dict(subjects)}")
        print(f"Question types: {dict(types)}\n")

        legacy = {}
        paper_index = {uid: i for i, uid in enumerate(upload_ids)}
        for q in combined_sample:
            synthetic_number = paper_index[q.upload_id] * 100_000 + (q.source_question_number or 0)
            legacy[synthetic_number] = _snapshot(q)

        results = {}
        for label, batch_size in (("unbatched", 1), (f"batched-{args.batch_size}", args.batch_size)):
            settings = get_settings()
            original = settings.classification_batch_size
            settings.classification_batch_size = batch_size
            try:
                throwaway, key_map = _copy_into_throwaway(db, sources, combined_sample, label)
                job = ClassificationJob(upload_id=throwaway.id, status="queued")
                db.add(job)
                db.commit()
                job_result = run_classification_job(db, job)
                print(f"[{label}] job result: {job_result}")

                stage = "classification_batch" if batch_size > 1 else "classification"
                usage = _usage_stats(db, stage, throwaway.id)
                print(f"[{label}] usage: {usage}")

                contamination = _contamination_check(db, throwaway.id, batch_size) if batch_size > 1 else []
                if contamination:
                    print(f"[{label}] CONTAMINATION WARNINGS: {len(contamination)}")
                    for w in contamination[:10]:
                        print(f"    {w}")
                else:
                    print(f"[{label}] contamination check: clean")

                copies = db.query(Question).filter(Question.upload_id == throwaway.id).all()
                by_number = {c.source_question_number: c for c in copies}
                results[label] = {
                    "job": job_result, "usage": usage, "by_number": by_number,
                    "upload_id": str(throwaway.id), "contamination": len(contamination),
                }
                print()
            finally:
                settings.classification_batch_size = original

        print("=" * 78)
        print(f"ACCURACY vs. real legacy classification (n={len(legacy)})")
        print("=" * 78)
        numbers = sorted(legacy.keys())
        n = len(numbers)
        for label, data in results.items():
            by_number = data["by_number"]
            present = [x for x in numbers if x in by_number]
            missing = n - len(present)
            subj = sum(1 for x in present if by_number[x].subject == legacy[x]["subject"])
            chap = sum(1 for x in present if by_number[x].chapter == legacy[x]["chapter"])
            top = sum(1 for x in present if by_number[x].topic == legacy[x]["topic"])
            diff = sum(1 for x in present if by_number[x].difficulty == legacy[x]["difficulty"])
            time_diffs = [
                abs((by_number[x].estimated_time_seconds or 0) - (legacy[x]["estimated_time_seconds"] or 0))
                for x in present if by_number[x].estimated_time_seconds is not None
                and legacy[x]["estimated_time_seconds"] is not None
            ]
            print(f"\n[{label}] present={len(present)}/{n} (missing/failed={missing})")
            print(f"  subject:    {subj}/{len(present)} ({100*subj/len(present):.0f}%)")
            print(f"  chapter:    {chap}/{len(present)} ({100*chap/len(present):.0f}%)")
            print(f"  topic:      {top}/{len(present)} ({100*top/len(present):.0f}%)")
            print(f"  difficulty: {diff}/{len(present)} ({100*diff/len(present):.0f}%)")
            if time_diffs:
                print(f"  estimated_time: mean abs diff = {statistics.mean(time_diffs):.0f}s, "
                      f"median = {statistics.median(time_diffs):.0f}s")

        print("\n" + "=" * 78)
        print("COST / LATENCY / CALLS / RELIABILITY (real, measured)")
        print("=" * 78)
        for label, data in results.items():
            u = data["usage"]
            j = data["job"]
            print(f"\n[{label}]")
            print(f"  successful calls: {u['successful_calls']}  (failed attempts incl. retries: {u['failed_attempts']})")
            print(f"  questions done/failed/retried: {j['questions_done']}/{j['questions_failed']}/{j['questions_retried']}")
            print(f"  questions per call: {j['questions_done']/max(u['successful_calls'],1):.2f}")
            print(f"  avg input tokens: {u['avg_input_tokens']:.0f}   avg output tokens: {u['avg_output_tokens']:.0f}")
            print(f"  avg latency: {u['avg_latency_ms']:.0f}ms")
            print(f"  total cost: ${u['total_cost_usd']:.5f}   (${u['total_cost_usd']/max(j['questions_done'],1):.6f}/question)")
            print(f"  cross-question contamination flags: {data['contamination']}")

        print(f"\nThrowaway uploads: " + ", ".join(f"{label}={d['upload_id']}" for label, d in results.items()))
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
