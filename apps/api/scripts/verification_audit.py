"""Independent Verification Audit — READ-ONLY, no writes of any kind.

For every APPROVED question that already has an answer key, independently
re-solves it (app/ai_pipeline/solver.py), deterministically checks the
result where possible (app/ai_pipeline/deterministic_verifier.py), and —
unless deterministic proof + high solver confidence already settle it —
independently AI-verifies it (app/ai_pipeline/verifier.py). Classifies each
question by comparing the freshly-derived canonical answer against the
EXISTING stored `is_correct` option:

    MATCH        — independently confirmed, agrees with the stored answer
    MISMATCH     — independently confirmed, DISAGREES with the stored answer
                   (the exact shape of the real Kc bug this whole
                   architecture exists to catch)
    NEEDS_REVIEW — genuine ambiguity / solver-verifier disagreement, no
                   confident canonical answer reached
    UNSOLVABLE   — the solver itself could not solve it, or the verifier
                   determined the question itself is broken

...plus an OPERATIONAL (not a verdict) outcome:

    QUOTA_DEFERRED — we could NOT determine an answer because Gemini's
                     quota/rate limit was hit. This is never "the question
                     is wrong" — it means "try again later". A deferred
                     question is never written into status_counts as any
                     of the four verdicts above, and is automatically
                     retried on the next run of this same checkpoint
                     (never silently dropped, never treated as failed).

This script calls the EXACT SAME functions the live Celery verification
pipeline uses (app/ai_pipeline/verification_service.py's `_verify_one` and
`decide_verification_outcome`) — no duplicated AI-calling or decision
logic — but goes through a wrapper that never calls db.commit() and never
mutates an ORM object. The session is put into a hard Postgres read-only
transaction before any query runs, same guarantee
scripts/question_bank_integrity_audit.py already uses, so even a mistake in
this script cannot write to the database.

Per instruction: this run does NOT modify the question bank. No `is_correct`
change, no `status` change, no `verification_status` change — comparison
and reporting only. Remediation is a separate, later, explicitly-approved
step.

BATCHING / RESUME (Memory.md's quota-safety investigation): the full
eligible-question ID list is computed ONCE and frozen into a checkpoint
file (docs/<prefix>-checkpoint.json) — batches are deterministic slices of
that frozen list, so re-running never overlaps or reprocesses a completed
batch differently. Re-running the SAME command with the SAME
--output-prefix automatically resumes: already-COMPLETED questions are
reused (zero new AI calls), QUOTA_DEFERRED questions from a prior run are
retried, and processing continues from wherever it left off. If Gemini's
quota looks globally exhausted (a run of consecutive quota failures — see
app/ai_pipeline/quota_guard.QuotaCircuitBreaker), the run stops cleanly
rather than burning further attempts questio-by-question rediscovering the
same exhaustion.

    # See eligible/reusable/fresh counts and batch count — makes ZERO AI calls.
    python -m scripts.verification_audit --plan

    # Process batches of 50, 2 concurrent workers, until done or quota-deferred.
    # Re-run the identical command later to resume automatically.
    python -m scripts.verification_audit --batch-size 50 --workers 2

    # Small/scoped runs (unchanged from before):
    python -m scripts.verification_audit --limit 20
    python -m scripts.verification_audit --question-ids-file sample_ids.txt --output-prefix sample
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import selectinload

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from app.ai_pipeline.quota_guard import QuotaCircuitBreaker, classify_error
from app.ai_pipeline.verification_service import (
    VERIFICATION_ENGINE_VERSION,
    _PendingVerification,
    _verify_one,  # deliberate reuse of the live pipeline's own logic — see module docstring
    decide_verification_outcome,
)
from app.core import storage
from app.core.config import get_settings
from app.core.db import SessionLocal
from app.core.parallel import run_concurrent
from app.questions import ingestion_models  # noqa: F401 - registers Upload for Question.upload_id FK
from app.questions.ingestion_models import Upload
from app.questions.models import Question

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger("verification_audit")

REPO_ROOT = Path(__file__).resolve().parents[3]

SUBJECTS = ["Physics", "Chemistry", "Botany", "Zoology"]
DIFFICULTIES = ["easy", "medium", "hard"]
AUDIT_STATUSES = ("MATCH", "MISMATCH", "NEEDS_REVIEW", "UNSOLVABLE")

# Consecutive quota-classified failures (across DIFFERENT questions) before
# the run assumes exhaustion is global rather than per-question and stops
# submitting further work. See app/ai_pipeline/quota_guard.QuotaCircuitBreaker.
DEFAULT_QUOTA_CIRCUIT_THRESHOLD = 3

# Historical reference point ONLY (from the 42-question sample runs this
# session — see Memory.md), NOT a guarantee: roughly this fraction of
# questions were settled by deterministic proof + high solver confidence
# alone, skipping the AI verifier call. --plan uses this purely to give a
# rough expected-verifier-call estimate; the real number depends on this
# specific batch's actual question mix (how many are numeric/algebraic vs
# conceptual) and is only known for certain after running.
HISTORICAL_VERIFIER_SKIP_RATE = 0.24


def _existing_correct_index(question: Question) -> int | None:
    ordered = sorted(question.options, key=lambda o: o.order_index)
    for i, o in enumerate(ordered):
        if o.is_correct:
            return i
    return None


def _to_pending(question: Question, crop_bytes: bytes) -> _PendingVerification:
    return _PendingVerification(
        id=question.id,
        stem_text=question.stem_text or "",
        options=[o.content for o in sorted(question.options, key=lambda o: o.order_index)],
        question_type=question.question_type,
        subject=question.subject,
        chapter=question.chapter,
        topic=question.topic,
        existing_correct_option_order_index=_existing_correct_index(question),
        crop_bytes=crop_bytes,
    )


def classify_for_audit(outcome, pieces: dict) -> str:
    """Maps the live pipeline's 3-way outcome.status ('verified' /
    'needs_review' / 'failed') onto the audit's finer 4-way classification,
    reusing decide_verification_outcome's exact reasoning rather than
    re-deriving it — see module docstring."""
    solver_result = pieces.get("solver_result")
    if solver_result is None or solver_result.status == "NEEDS_REVIEW":
        return "UNSOLVABLE"
    if outcome.status == "failed":
        return "UNSOLVABLE"
    if outcome.status == "verified":
        return "MATCH"
    if outcome.status == "needs_review" and outcome.canonical_option_order_index is not None:
        return "MISMATCH"
    return "NEEDS_REVIEW"


@dataclass
class AuditRecord:
    question: Question
    audit_status: str
    outcome_reason: str
    existing_correct_option_order_index: int | None
    canonical_option_order_index: int | None
    pieces: dict
    item_attempts: int = 1
    item_duration_seconds: float | None = None


def load_eligible_questions(
    db, upload_id: uuid.UUID | None, limit: int | None, question_ids: list[uuid.UUID] | None = None
) -> list[Question]:
    """Deterministic ordering (source_page_number, source_question_number,
    then id as a final tiebreaker) — the same query always returns the
    same order for the same static scope, which is what makes fixed
    batch boundaries safe (item 8)."""
    query = (
        db.query(Question)
        .options(selectinload(Question.options))
        .filter(Question.status == "approved", Question.answer_key_confidence.is_not(None))
    )
    if question_ids is not None:
        query = query.filter(Question.id.in_(question_ids))
    if upload_id is not None:
        query = query.filter(Question.upload_id == upload_id)
    query = query.order_by(Question.source_page_number, Question.source_question_number, Question.id)
    if limit:
        query = query.limit(limit)
    return query.all()


def build_flat_record(rec: AuditRecord, *, batch_number: int | None = None) -> dict:
    q = rec.question
    ordered = sorted(q.options, key=lambda o: o.order_index)
    existing_text = (
        ordered[rec.existing_correct_option_order_index].content
        if rec.existing_correct_option_order_index is not None else None
    )
    canonical_text = (
        ordered[rec.canonical_option_order_index].content
        if rec.canonical_option_order_index is not None else None
    )
    solver = rec.pieces.get("solver_result")
    verifier = rec.pieces.get("verifier_result")
    deterministic = rec.pieces.get("deterministic_result")
    return {
        "question_id": str(q.id),
        "subject": q.subject,
        "chapter": q.chapter,
        "topic": q.topic,
        "difficulty": q.difficulty,
        "audit_status": rec.audit_status,
        "mismatch_type": ("answer_disagreement" if rec.audit_status == "MISMATCH" else None),
        "existing_correct_option_text": existing_text,
        "independently_derived_answer": solver.derived_answer if solver else None,
        "canonical_option_text": canonical_text,
        "solver_status": solver.status if solver else None,
        "solver_confidence": solver.confidence if solver else None,
        "solver_model": rec.pieces.get("solver_model"),
        "deterministic_checked": deterministic.checked if deterministic else None,
        "deterministic_matched_option_order_index": deterministic.matched_option_order_index if deterministic else None,
        "deterministic_method": deterministic.method if deterministic else None,
        "verifier_verdict": verifier.verdict if verifier else None,
        "verifier_ran": verifier is not None,
        "verifier_model": rec.pieces.get("verifier_model"),
        "verifier_attempts": rec.pieces.get("verifier_attempts", 0),
        "item_attempts": rec.item_attempts,
        "item_duration_seconds": rec.item_duration_seconds,
        "proposed_verification_status": (
            {"MATCH": "verified", "MISMATCH": "needs_review", "NEEDS_REVIEW": "needs_review", "UNSOLVABLE": "needs_review"}
            .get(rec.audit_status, "needs_review")
        ),
        "reason": rec.outcome_reason,
        "verification_engine_version": VERIFICATION_ENGINE_VERSION,
        "batch_number": batch_number,
        "outcome_kind": "completed",
    }


# ============================================================================
# Quota-aware per-item wrapper (item 3/4/5/11) — classifies failures and
# converts a QUOTA or PERMANENT exception into a normal (non-raised) return
# value, so run_concurrent's own retry mechanism only ever engages for
# genuinely TRANSIENT failures. Lives entirely in this script — does not
# touch verification_service.py's decision logic, solver.py, verifier.py,
# or deterministic_verifier.py.
# ============================================================================

def _verify_one_quota_aware(pending: _PendingVerification, circuit_breaker: QuotaCircuitBreaker) -> dict:
    if circuit_breaker.is_tripped():
        return {"outcome_kind": "deferred", "reason": "Quota circuit breaker already tripped this run."}
    started = time.monotonic()
    try:
        pieces = _verify_one(pending, None)
        circuit_breaker.record_success_or_non_quota_outcome()
        pieces["_duration_seconds"] = time.monotonic() - started
        return {"outcome_kind": "completed", "pieces": pieces}
    except Exception as exc:
        category = classify_error(exc)
        if category == "quota":
            circuit_breaker.record_quota_failure()
            return {"outcome_kind": "deferred", "reason": f"Quota/rate-limit error: {exc}"}
        if category == "permanent":
            circuit_breaker.record_success_or_non_quota_outcome()
            return {"outcome_kind": "permanent_failed", "reason": f"{type(exc).__name__}: {exc}"}
        # transient — re-raise so run_concurrent's existing bounded retry
        # (max_retries, immediate) handles it, exactly as before this round.
        raise


def run_batch(
    db, questions: list[Question], *, circuit_breaker: QuotaCircuitBreaker, workers: int, batch_number: int,
) -> list[dict]:
    """Processes ONE batch. Returns one flat-record-shaped dict per
    question — 'completed' ones have the full verdict fields (via
    build_flat_record); 'deferred'/'permanent_failed' ones are minimal
    (question_id + reason), never counted as a verdict."""
    by_id = {q.id: q for q in questions}

    logger.info("[batch %d] Fetching %d crop image(s)...", batch_number, len(questions))
    crop_bytes_by_id: dict[uuid.UUID, bytes] = {}
    for r in run_concurrent(
        questions, lambda q: storage.get_bytes(q.source_page_image_url), max_workers=workers, max_retries=2,
    ):
        if r.ok:
            crop_bytes_by_id[r.item.id] = r.result
        else:
            logger.error("[batch %d] Question %s: crop fetch failed: %s", batch_number, r.item.id, r.error)

    pending = [_to_pending(by_id[qid], crop_bytes) for qid, crop_bytes in crop_bytes_by_id.items()]

    logger.info(
        "[batch %d] Independently verifying %d question(s), %d worker(s)...", batch_number, len(pending), workers,
    )
    results: list[dict] = []
    done = 0
    for r in run_concurrent(
        pending, lambda pq: _verify_one_quota_aware(pq, circuit_breaker), max_workers=workers, max_retries=2,
    ):
        done += 1
        pending_q = r.item
        question = by_id[pending_q.id]

        if not r.ok:
            # Only reachable for a TRANSIENT failure that exhausted even
            # run_concurrent's own retries — quota/permanent never raise
            # out of _verify_one_quota_aware.
            logger.error(
                "[batch %d] Question %s: transient failure exhausted retries: %s",
                batch_number, pending_q.id, r.error,
            )
            results.append({
                "question_id": str(pending_q.id), "outcome_kind": "permanent_failed",
                "reason": f"Transient failure exhausted retries: {r.error}", "batch_number": batch_number,
            })
            continue

        outcome_kind = r.result.get("outcome_kind")
        if outcome_kind in ("deferred", "permanent_failed"):
            logger.warning(
                "[batch %d] Question %s: %s — %s", batch_number, pending_q.id, outcome_kind, r.result.get("reason"),
            )
            results.append({
                "question_id": str(pending_q.id), "outcome_kind": outcome_kind,
                "reason": r.result.get("reason"), "batch_number": batch_number,
            })
            continue

        pieces = r.result["pieces"]
        outcome = decide_verification_outcome(
            solver_result=pieces["solver_result"],
            deterministic_result=pieces["deterministic_result"],
            verifier_result=pieces["verifier_result"],
            verifier_skipped=pieces["verifier_skipped"],
            existing_correct_option_order_index=pending_q.existing_correct_option_order_index,
        )
        audit_status = classify_for_audit(outcome, pieces)
        rec = AuditRecord(
            question=question, audit_status=audit_status, outcome_reason=outcome.reason,
            existing_correct_option_order_index=pending_q.existing_correct_option_order_index,
            canonical_option_order_index=outcome.canonical_option_order_index, pieces=pieces,
            item_attempts=r.attempts, item_duration_seconds=pieces.get("_duration_seconds"),
        )
        results.append(build_flat_record(rec, batch_number=batch_number))

        if done % 10 == 0 or done == len(pending):
            logger.info("[batch %d] %d / %d", batch_number, done, len(pending))

    return results


# ============================================================================
# Checkpoint (item 6/8/9) — the resumable state. sorted_question_ids is
# computed ONCE and frozen; batch slicing is always taken from THIS frozen
# list, never re-queried, so batch boundaries can never shift or overlap
# across resumed runs even if the underlying DB changes in the meantime.
# ============================================================================

def checkpoint_path(prefix: str, base_dir: Path | None = None) -> Path:
    return (base_dir or REPO_ROOT / "docs") / f"{prefix}-checkpoint.json"


def load_checkpoint(prefix: str, base_dir: Path | None = None) -> dict | None:
    path = checkpoint_path(prefix, base_dir)
    if not path.exists():
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_checkpoint(prefix: str, checkpoint: dict, base_dir: Path | None = None) -> None:
    checkpoint["last_updated_at"] = datetime.now(timezone.utc).isoformat()
    checkpoint_path(prefix, base_dir).write_text(json.dumps(checkpoint, indent=2, default=str), encoding="utf-8")


def batch_slices(ids: list[str], batch_size: int) -> list[list[str]]:
    """Pure, deterministic slicing of an already-frozen, already-sorted ID
    list — the mechanism that makes batch boundaries safe (item 8): the
    same `ids`/`batch_size` always produce the same slices, so batch N is
    always exactly the same set of questions across resumed runs, and no
    two batches ever share an ID."""
    if batch_size <= 0:
        raise ValueError("batch_size must be positive")
    return [ids[i:i + batch_size] for i in range(0, len(ids), batch_size)]


def pending_ids_for_run(checkpoint: dict, force_set: set[str] | None = None) -> list[str]:
    """Which question IDs this run should actually attempt: everything in
    the frozen sorted list that isn't already a COMPLETED result — unless
    explicitly named in force_set (item 15: the only way to reprocess an
    already-completed question). QUOTA_DEFERRED and permanent_failed are
    NOT treated as done — both are naturally retried on a normal rerun,
    without needing --force-reverify-ids-file."""
    force_set = force_set or set()
    done = set(checkpoint["results"].keys()) - force_set
    return [qid for qid in checkpoint["sorted_question_ids"] if qid not in done]


def new_checkpoint(sorted_ids: list[str], batch_size: int, scope: dict) -> dict:
    return {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "verification_engine_version": VERIFICATION_ENGINE_VERSION,
        "scope": scope,
        "batch_size": batch_size,
        "sorted_question_ids": sorted_ids,
        "results": {},     # question_id -> completed flat record
        "deferred": {},    # question_id -> {"reason", "batch_number", "deferred_at"}
        "permanent_failed": {},  # question_id -> {"reason", "batch_number", "failed_at"}
        "batches": [],      # per-batch summaries
    }


def _write_reports(prefix: str, checkpoint: dict) -> None:
    """Regenerates the human-facing docs/<prefix>.{md,json} report from the
    checkpoint's current accumulated state — safe to call after every
    batch (or every question); it's a pure projection, not additional
    source-of-truth state."""
    out_json = REPO_ROOT / "docs" / f"{prefix}.json"
    out_md = REPO_ROOT / "docs" / f"{prefix}.md"

    flat_records = list(checkpoint["results"].values())
    status_counts = defaultdict(int)
    subject_stats = {s: defaultdict(int) for s in SUBJECTS}
    chapter_stats: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    difficulty_stats = {d: defaultdict(int) for d in DIFFICULTIES}
    for flat in flat_records:
        status_counts[flat["audit_status"]] += 1
        subj = flat["subject"] if flat["subject"] in SUBJECTS else None
        if subj:
            subject_stats[subj]["total"] += 1
            subject_stats[subj][flat["audit_status"]] += 1
        chap = flat["chapter"] or "(unknown)"
        chapter_stats[chap]["total"] += 1
        chapter_stats[chap][flat["audit_status"]] += 1
        diff = flat["difficulty"] if flat["difficulty"] in DIFFICULTIES else None
        if diff:
            difficulty_stats[diff]["total"] += 1
            difficulty_stats[diff][flat["audit_status"]] += 1

    total_eligible = len(checkpoint["sorted_question_ids"])
    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "verification_engine_version": VERIFICATION_ENGINE_VERSION,
        "total_eligible": total_eligible,
        "total_completed": len(flat_records),
        "total_deferred": len(checkpoint["deferred"]),
        "total_permanent_failed": len(checkpoint["permanent_failed"]),
        "total_pending": total_eligible - len(flat_records) - len(checkpoint["deferred"]) - len(checkpoint["permanent_failed"]),
        "status_counts": dict(status_counts),
        "batches_run": len(checkpoint["batches"]),
    }
    mismatches = [f for f in flat_records if f["audit_status"] == "MISMATCH"]

    out_json.write_text(
        json.dumps(
            {
                "summary": summary, "records": flat_records, "mismatches": mismatches,
                "deferred": checkpoint["deferred"], "permanent_failed": checkpoint["permanent_failed"],
                "batches": checkpoint["batches"],
            },
            indent=2, default=str,
        ),
        encoding="utf-8",
    )
    _write_md_report(out_md, summary, subject_stats, difficulty_stats, chapter_stats, mismatches, checkpoint)


def _write_md_report(out_md, summary, subject_stats, difficulty_stats, chapter_stats, mismatches, checkpoint) -> None:
    lines: list[str] = []
    a = lines.append

    a("# ConceptDNA — Independent Verification Audit\n")
    a(f"Generated: {summary['generated_at']}\n")
    a(f"Verification engine version: `{summary['verification_engine_version']}`\n")
    a("**This is a read-only audit. No database records were modified — the session ran under a "
      "hard Postgres `SET TRANSACTION READ ONLY`. No `is_correct`, `status`, or `verification_status` "
      "changed on any question.**\n")

    a("## Progress\n")
    a("| Metric | Count |")
    a("| --- | ---: |")
    a(f"| Total eligible | {summary['total_eligible']} |")
    a(f"| Completed | {summary['total_completed']} |")
    a(f"| Quota-deferred (will retry automatically on next run) | {summary['total_deferred']} |")
    a(f"| Permanently failed (not retried automatically) | {summary['total_permanent_failed']} |")
    a(f"| Still pending | {summary['total_pending']} |")
    a(f"| Batches run so far | {summary['batches_run']} |\n")

    a("## Methodology\n")
    a(
        "Every already-answer-keyed `approved` question is independently re-solved from scratch "
        "(the existing answer key is never shown to the solver), deterministically symbolic-checked "
        "where the options are parseable algebra, and — unless deterministic proof plus high solver "
        "confidence already settle it — independently AI-verified by a second, separate model call. "
        "The freshly-derived canonical answer is compared against the EXISTING stored `is_correct` "
        "option:\n\n"
        "- **MATCH** — independently confirmed, agrees with the stored answer.\n"
        "- **MISMATCH** — independently confirmed, but DISAGREES with the stored answer — never "
        "auto-corrected, only reported.\n"
        "- **NEEDS_REVIEW** — genuine ambiguity or solver/verifier disagreement.\n"
        "- **UNSOLVABLE** — the independent solver could not solve it, or the verifier judged the "
        "question itself broken.\n"
        "- **QUOTA_DEFERRED** (not a verdict) — Gemini's quota/rate limit was hit before an answer "
        "could be determined. Automatically retried on the next run of this same checkpoint.\n"
    )

    a("## Overall Summary (completed questions only)\n")
    a("| Status | Count |")
    a("| --- | ---: |")
    for status in AUDIT_STATUSES:
        a(f"| {status} | {summary['status_counts'].get(status, 0)} |")
    a(f"| **Total completed** | **{summary['total_completed']}** |\n")

    a("## By Subject\n")
    a("| Subject | Total | MATCH | MISMATCH | NEEDS_REVIEW | UNSOLVABLE |")
    a("| --- | ---: | ---: | ---: | ---: | ---: |")
    for s, st in subject_stats.items():
        a(f"| {s} | {st.get('total', 0)} | {st.get('MATCH', 0)} | {st.get('MISMATCH', 0)} | "
          f"{st.get('NEEDS_REVIEW', 0)} | {st.get('UNSOLVABLE', 0)} |")
    a("")

    a("## By Difficulty\n")
    a("| Difficulty | Total | MATCH | MISMATCH | NEEDS_REVIEW | UNSOLVABLE |")
    a("| --- | ---: | ---: | ---: | ---: | ---: |")
    for d, st in difficulty_stats.items():
        a(f"| {d} | {st.get('total', 0)} | {st.get('MATCH', 0)} | {st.get('MISMATCH', 0)} | "
          f"{st.get('NEEDS_REVIEW', 0)} | {st.get('UNSOLVABLE', 0)} |")
    a("")

    a("## By Chapter (mismatches and needs-review only)\n")
    a("| Chapter | Total | MISMATCH | NEEDS_REVIEW |")
    a("| --- | ---: | ---: | ---: |")
    for chap, st in sorted(chapter_stats.items(), key=lambda kv: -(kv[1].get("MISMATCH", 0) + kv[1].get("NEEDS_REVIEW", 0))):
        if st.get("MISMATCH", 0) == 0 and st.get("NEEDS_REVIEW", 0) == 0:
            continue
        a(f"| {chap} | {st.get('total', 0)} | {st.get('MISMATCH', 0)} | {st.get('NEEDS_REVIEW', 0)} |")
    a("")

    a(f"## MISMATCH detail ({len(mismatches)} total, showing all)\n")
    for m in mismatches:
        a(f"### Question `{m['question_id']}`\n")
        a(f"- Subject/Chapter/Topic: {m['subject']} / {m['chapter']} / {m['topic']} (difficulty: {m['difficulty']})")
        a(f"- **Stored answer:** {m['existing_correct_option_text']!r}")
        a(f"- **Independently derived answer:** {m['independently_derived_answer']!r} "
          f"(-> canonical option: {m['canonical_option_text']!r})")
        a(f"- Solver confidence: {m['solver_confidence']}, deterministic checked: {m['deterministic_checked']}, "
          f"verifier ran: {m['verifier_ran']} (verdict: {m['verifier_verdict']})")
        a(f"- Reason: {m['reason']}\n")
    if not mismatches:
        a("_No mismatches found so far._\n")

    a(f"## Batch history ({len(checkpoint['batches'])} batch(es) run)\n")
    a("| Batch | Questions | Completed | Deferred | Failed | Solver calls | Verifier calls | Elapsed (s) |")
    a("| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for b in checkpoint["batches"]:
        a(f"| {b['batch_number']} | {b['question_count']} | {b['completed']} | {b['deferred']} | "
          f"{b['permanent_failed']} | {b['solver_calls']} | {b['verifier_calls']} | {b['elapsed_seconds']} |")
    a("")

    out_md.write_text("\n".join(lines), encoding="utf-8")


# ============================================================================
# Plan mode (item 7) — zero AI calls, read-only DB queries only.
# ============================================================================

def cmd_plan(db, upload_id, limit, question_ids, batch_size, output_prefix, reuse_from) -> int:
    questions = load_eligible_questions(db, upload_id, limit, question_ids=question_ids)
    total_eligible = len(questions)

    reusable_ids: set[str] = set()
    checkpoint = load_checkpoint(output_prefix)
    if checkpoint:
        reusable_ids |= set(checkpoint["results"].keys())
    if reuse_from:
        with open(reuse_from, encoding="utf-8") as f:
            prev = json.load(f)
        reusable_ids |= {r["question_id"] for r in prev["records"]}

    eligible_ids = {str(q.id) for q in questions}
    reusable_in_scope = reusable_ids & eligible_ids
    fresh_needed = len(eligible_ids) - len(reusable_in_scope)
    num_batches = -(-fresh_needed // batch_size) if batch_size else 0  # ceil div

    expected_solver_calls = fresh_needed
    expected_verifier_calls = round(fresh_needed * (1 - HISTORICAL_VERIFIER_SKIP_RATE))

    print("=" * 70)
    print("VERIFICATION AUDIT — PLAN (read-only, zero AI calls made)")
    print("=" * 70)
    print(f"Total eligible questions (approved, answer-keyed, in scope): {total_eligible}")
    print(f"Already reusable (checkpoint and/or --reuse-from):           {len(reusable_in_scope)}")
    print(f"Requiring fresh AI verification:                             {fresh_needed}")
    print(f"Batch size:                                                  {batch_size}")
    print(f"Number of batches needed:                                   {num_batches}")
    print(f"Expected solver calls (1 per fresh question):               {expected_solver_calls}")
    print(
        f"Expected verifier calls (historical ~{int((1 - HISTORICAL_VERIFIER_SKIP_RATE) * 100)}% of fresh questions "
        f"— NOT a guarantee, depends on this batch's actual question mix): {expected_verifier_calls}"
    )
    print("=" * 70)
    print("No database records were modified. No AI calls were made.")
    return 0


# ============================================================================
# Batch-loop entrypoint (item 1/6/9/11) — resumable, checkpointed.
# ============================================================================

def cmd_run(db, upload_id, limit, question_ids, batch_size, workers, output_prefix, reuse_from, force_ids) -> int:
    checkpoint = load_checkpoint(output_prefix)
    if checkpoint is None:
        questions = load_eligible_questions(db, upload_id, limit, question_ids=question_ids)
        sorted_ids = [str(q.id) for q in questions]
        scope = {
            "upload_id": str(upload_id) if upload_id else None, "limit": limit,
            "question_ids_scope": [str(i) for i in question_ids] if question_ids else None,
        }
        checkpoint = new_checkpoint(sorted_ids, batch_size, scope)
        logger.info("New checkpoint created: %d eligible question(s), batch size %d.", len(sorted_ids), batch_size)

        if reuse_from:
            with open(reuse_from, encoding="utf-8") as f:
                prev = json.load(f)
            seeded = 0
            for r in prev["records"]:
                if r["question_id"] in set(sorted_ids):
                    checkpoint["results"][r["question_id"]] = {**r, "outcome_kind": "completed", "batch_number": None}
                    seeded += 1
            logger.info("Seeded %d question(s) from --reuse-from (%s) — zero AI calls for these.", seeded, reuse_from)
        save_checkpoint(output_prefix, checkpoint)
    else:
        logger.info(
            "Resuming existing checkpoint: %d/%d completed, %d deferred, %d permanently failed.",
            len(checkpoint["results"]), len(checkpoint["sorted_question_ids"]),
            len(checkpoint["deferred"]), len(checkpoint["permanent_failed"]),
        )

    by_id_query = (
        db.query(Question).options(selectinload(Question.options))
        .filter(Question.id.in_([uuid.UUID(i) for i in checkpoint["sorted_question_ids"]]))
    )
    questions_by_id = {str(q.id): q for q in by_id_query.all()}

    # QUOTA_DEFERRED and permanent_failed are NOT "done" — deferred always
    # retries automatically; permanent_failed is surfaced but also
    # retried here (a permanent failure from a since-fixed transient bug,
    # or a request the operator wants another shot at, is safe to retry —
    # it simply costs one more attempt, never silently reprocesses a
    # COMPLETED verdict, which is the one thing item 15 explicitly forbids
    # without --force-reverify-ids-file). See pending_ids_for_run's
    # docstring for the exact rule, and test_verification_audit.py for the
    # tests pinning this behavior.
    pending_ids = [qid for qid in pending_ids_for_run(checkpoint, force_ids) if qid in questions_by_id]
    logger.info("%d question(s) remain to process this run.", len(pending_ids))
    if not pending_ids:
        logger.info("Nothing left to do — all eligible questions are completed or reused.")
        _write_reports(output_prefix, checkpoint)
        return 0

    circuit_breaker = QuotaCircuitBreaker(threshold=DEFAULT_QUOTA_CIRCUIT_THRESHOLD)
    batch_size = checkpoint["batch_size"]
    starting_batch_number = len(checkpoint["batches"]) + 1

    for batch_index, batch_ids in enumerate(batch_slices(pending_ids, batch_size)):
        batch_number = starting_batch_number + batch_index
        batch_questions = [questions_by_id[qid] for qid in batch_ids]

        if circuit_breaker.is_tripped():
            logger.warning(
                "Quota circuit breaker already tripped — deferring remaining %d question(s) in this "
                "run without attempting them.", len(batch_ids),
            )
            now = datetime.now(timezone.utc).isoformat()
            for qid in batch_ids:
                checkpoint["deferred"][qid] = {
                    "reason": "Quota circuit breaker tripped before this batch started.",
                    "batch_number": batch_number, "deferred_at": now,
                }
            save_checkpoint(output_prefix, checkpoint)
            continue

        batch_started = time.monotonic()
        outcomes = run_batch(
            db, batch_questions, circuit_breaker=circuit_breaker, workers=workers, batch_number=batch_number,
        )
        elapsed = round(time.monotonic() - batch_started, 1)

        now = datetime.now(timezone.utc).isoformat()
        completed = deferred = permanent_failed = solver_calls = verifier_calls = 0
        for o in outcomes:
            qid = o["question_id"]
            if o["outcome_kind"] == "completed":
                checkpoint["results"][qid] = o
                checkpoint["deferred"].pop(qid, None)
                checkpoint["permanent_failed"].pop(qid, None)
                completed += 1
                if o.get("solver_status") is not None:
                    solver_calls += 1
                if o.get("verifier_ran"):
                    verifier_calls += 1
            elif o["outcome_kind"] == "deferred":
                checkpoint["deferred"][qid] = {"reason": o["reason"], "batch_number": batch_number, "deferred_at": now}
                deferred += 1
            else:  # permanent_failed
                checkpoint["permanent_failed"][qid] = {"reason": o["reason"], "batch_number": batch_number, "failed_at": now}
                permanent_failed += 1
            # Checkpoint written after EVERY question, not just every
            # batch (item 6) — cheap for a JSON file this size, and a
            # crash mid-batch loses at most the in-flight items, never
            # anything already completed.
            save_checkpoint(output_prefix, checkpoint)

        checkpoint["batches"].append({
            "batch_number": batch_number, "question_ids": batch_ids, "question_count": len(batch_ids),
            "completed": completed, "deferred": deferred, "permanent_failed": permanent_failed,
            "solver_calls": solver_calls, "verifier_calls": verifier_calls, "elapsed_seconds": elapsed,
            "started_at": now,
        })
        save_checkpoint(output_prefix, checkpoint)
        _write_reports(output_prefix, checkpoint)

        logger.info(
            "[batch %d] done: %d completed, %d deferred, %d failed, %.1fs elapsed.",
            batch_number, completed, deferred, permanent_failed, elapsed,
        )

        if circuit_breaker.is_tripped():
            logger.warning("=" * 70)
            logger.warning(
                "Gemini quota appears exhausted (%d+ consecutive quota failures). Stopping this run "
                "cleanly — %d question(s) already completed and saved. Re-run the identical command "
                "later to resume automatically.", DEFAULT_QUOTA_CIRCUIT_THRESHOLD, len(checkpoint["results"]),
            )
            logger.warning("=" * 70)
            break

    _write_reports(output_prefix, checkpoint)
    remaining = (
        len(checkpoint["sorted_question_ids"]) - len(checkpoint["results"])
        - len(checkpoint["deferred"]) - len(checkpoint["permanent_failed"])
    )
    logger.info("=" * 70)
    logger.info("RUN COMPLETE (read-only — nothing in the database was modified)")
    logger.info(
        "Completed: %d | Deferred: %d | Permanently failed: %d | Still pending: %d | Total eligible: %d",
        len(checkpoint["results"]), len(checkpoint["deferred"]), len(checkpoint["permanent_failed"]),
        remaining, len(checkpoint["sorted_question_ids"]),
    )
    if remaining or checkpoint["deferred"]:
        logger.info("Re-run the identical command to continue — already-completed questions will not be reprocessed.")
    logger.info("=" * 70)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", action="store_true", help="Report eligible/reusable/fresh/batch counts. Zero AI calls.")
    parser.add_argument("--limit", type=int, default=None, help="Cap the total eligible scope (mainly for --plan/testing).")
    parser.add_argument("--upload-id", type=str, default=None, help="Scope to one upload.")
    parser.add_argument(
        "--question-ids-file", type=str, default=None,
        help="Path to a text file, one question UUID per line — scopes eligibility to exactly this set.",
    )
    parser.add_argument(
        "--output-prefix", type=str, default="verification-audit",
        help="Checkpoint is docs/<prefix>-checkpoint.json; report is docs/<prefix>.{md,json}. Re-running "
        "with the SAME prefix resumes automatically.",
    )
    parser.add_argument(
        "--reuse-from", type=str, default=None,
        help="Path to a previous audit JSON report — question IDs found there seed the NEW checkpoint "
        "as already-completed (zero AI calls for them). Only used when creating a checkpoint for the "
        "first time; on resume the checkpoint's own accumulated results already serve this role.",
    )
    parser.add_argument(
        "--force-reverify-ids-file", type=str, default=None,
        help="One question UUID per line — re-verified fresh even if already completed in the checkpoint. "
        "The ONLY way to reprocess an already-completed question.",
    )
    parser.add_argument("--batch-size", type=int, default=50, help="Questions per batch (default 50).")
    parser.add_argument(
        "--workers", type=int, default=2,
        help="Concurrent workers (default 2 — conservative for Gemini free-tier quota; reliable "
        "completion matters more than raw throughput here).",
    )
    args = parser.parse_args()

    db = SessionLocal()
    # Hard read-only guarantee at the Postgres transaction level — same
    # belt-and-suspenders as question_bank_integrity_audit.py.
    db.execute(text("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY"))
    db.execute(text("SET TRANSACTION READ ONLY"))

    try:
        upload_id = uuid.UUID(args.upload_id) if args.upload_id else None
        question_ids = None
        if args.question_ids_file:
            with open(args.question_ids_file, encoding="utf-8") as f:
                question_ids = [uuid.UUID(line.strip()) for line in f if line.strip()]

        if args.plan:
            return cmd_plan(
                db, upload_id, args.limit, question_ids, args.batch_size, args.output_prefix, args.reuse_from,
            )

        force_ids = None
        if args.force_reverify_ids_file:
            with open(args.force_reverify_ids_file, encoding="utf-8") as f:
                force_ids = {line.strip() for line in f if line.strip()}

        return cmd_run(
            db, upload_id, args.limit, question_ids, args.batch_size, args.workers,
            args.output_prefix, args.reuse_from, force_ids,
        )
    finally:
        db.rollback()  # read-only transaction; nothing to commit, ever
        db.close()


if __name__ == "__main__":
    sys.exit(main())
