"""Student Content Formatting Audit — READ-ONLY, no writes of any kind.

Scope: question stems, options, and student-facing AI explanations
(Question.extra["answer_key"]["explanation"] / ["reasoning"]) — the content
surfaces a Student actually sees in the exam player and Solutions viewer.
This is NOT the answer-key-correctness audit
(question_bank_integrity_audit.py) — that checks whether the stored answer
agrees with the explanation's conclusion. This one only asks: is the raw
text presentable, or does it carry escape/markup artifacts a student would
see verbatim?

Follows the same hard-read-only-transaction pattern as
question_bank_integrity_audit.py.

    python -m scripts.content_formatting_audit
    python -m scripts.content_formatting_audit --samples 5
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from sqlalchemy import text
from sqlalchemy.orm import selectinload

from app.core.db import SessionLocal
from app.questions.models import Option, Question

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger("content_formatting_audit")

REPO_ROOT = Path(__file__).resolve().parents[3]
OUT_JSON = REPO_ROOT / "docs" / "content-formatting-audit.json"
BATCH_SIZE = 500

# ============================================================================
# Pattern definitions — each is (label, compiled regex, description).
# Patterns are checked against the RAW stored string, before any rendering.
# ============================================================================

PATTERNS: list[tuple[str, re.Pattern, str]] = [
    ("bare_backslash_command", re.compile(r"\\[a-zA-Z]+"), r"Raw LaTeX command, e.g. \frac \sqrt \text \alpha"),
    ("bare_backslash_space", re.compile(r"\\(?=\s|$)"), r'A lone "\ " (backslash immediately before whitespace/end) — the exact chemistry-option-separator artifact reported'),
    ("dollar_delimited", re.compile(r"\$[^$\n]+\$"), "$...$ inline math delimiter"),
    ("double_dollar", re.compile(r"\$\$"), "$$...$$ display math delimiter"),
    ("bracket_display_math", re.compile(r"\\\[|\\\]"), r"\[...\] display math delimiter"),
    ("paren_inline_math", re.compile(r"\\\(|\\\)"), r"\(...\) inline math delimiter"),
    ("markdown_bold", re.compile(r"\*\*[^*\n]+\*\*"), "Markdown **bold**"),
    ("markdown_italic_underscore", re.compile(r"(?<!_)_[^_\n]+_(?!_)"), "Markdown _italic_ / stray single underscore wrapping"),
    ("markdown_bullet", re.compile(r"(?m)^\s*[-*]\s+\S"), "Markdown bullet list marker at line start"),
    ("html_tag", re.compile(r"</?[a-zA-Z][a-zA-Z0-9]*(?:\s[^<>]*)?>"), "Raw HTML tag"),
    ("literal_escaped_newline", re.compile(r"\\r\\n|\\n|\\r"), r'Literal two-character "\n"/"\r" escape artifact instead of a real line break'),
    ("literal_escaped_quote", re.compile(r'\\"'), r'Literal \" — likely leaked JSON string-escaping'),
    ("multiple_spaces", re.compile(r"[ \t]{2,}"), "2+ consecutive spaces"),
    ("caret_or_brace", re.compile(r"[\^{}]"), "Bare ^ or { } (superscript/grouping used outside a recognized delimiter)"),
]

LONG_PARAGRAPH_CHARS = 400  # explanation with no paragraph break beyond this length


@dataclass
class FieldStats:
    field: str
    total_nonempty: int = 0
    pattern_hits: Counter = None
    long_unbroken: int = 0
    samples: dict = None

    def __post_init__(self):
        if self.pattern_hits is None:
            self.pattern_hits = Counter()
        if self.samples is None:
            self.samples = {}


def scan_field(stats: FieldStats, question_id: str, value: str | None, sample_cap: int) -> None:
    if not value or not value.strip():
        return
    stats.total_nonempty += 1
    for label, pattern, _desc in PATTERNS:
        if pattern.search(value):
            stats.pattern_hits[label] += 1
            bucket = stats.samples.setdefault(label, [])
            if len(bucket) < sample_cap:
                bucket.append({"question_id": question_id, "raw": value[:300]})
    if "\n" not in value and len(value) > LONG_PARAGRAPH_CHARS:
        stats.long_unbroken += 1
        bucket = stats.samples.setdefault("long_unbroken_paragraph", [])
        if len(bucket) < sample_cap:
            bucket.append({"question_id": question_id, "raw": value[:300], "length": len(value)})


def status_counts(db) -> dict[str, int]:
    rows = db.execute(text("SELECT status, count(*) FROM questions GROUP BY status")).all()
    return {r[0]: r[1] for r in rows}


def load_questions(db, only_approved: bool):
    q = db.query(Question).options(selectinload(Question.options)).order_by(Question.id)
    if only_approved:
        q = q.filter(Question.status == "approved")
    last_id = None
    while True:
        batch_q = q
        if last_id is not None:
            batch_q = db.query(Question).options(selectinload(Question.options)).order_by(Question.id).filter(Question.id > last_id)
            if only_approved:
                batch_q = batch_q.filter(Question.status == "approved")
        batch = batch_q.limit(BATCH_SIZE).all()
        if not batch:
            break
        yield from batch
        last_id = batch[-1].id


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=int, default=8, help="Max raw-text samples to keep per pattern.")
    parser.add_argument("--all-statuses", action="store_true", help="Include pending_review/rejected too (default: approved only, since that's what students see).")
    args = parser.parse_args()

    db = SessionLocal()
    db.execute(text("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY"))
    db.execute(text("SET TRANSACTION READ ONLY"))

    try:
        counts = status_counts(db)
        logger.info("Question bank status breakdown: %s", counts)

        stem_stats = FieldStats(field="stem_text")
        option_stats = FieldStats(field="option.content")
        explanation_stats = FieldStats(field="explanation (student-facing)")
        reasoning_stats = FieldStats(field="reasoning (admin-facing derivation)")

        total_questions = 0
        total_options = 0
        total_with_explanation = 0
        total_with_reasoning = 0
        question_type_counts: Counter = Counter()

        for q in load_questions(db, only_approved=not args.all_statuses):
            total_questions += 1
            question_type_counts[q.question_type] += 1
            scan_field(stem_stats, str(q.id), q.stem_text, args.samples)

            for opt in q.options:
                total_options += 1
                scan_field(option_stats, str(q.id), opt.content, args.samples)

            answer_key = (q.extra or {}).get("answer_key") or {}
            explanation = answer_key.get("explanation")
            reasoning = answer_key.get("reasoning")
            if explanation and explanation.strip():
                total_with_explanation += 1
                scan_field(explanation_stats, str(q.id), explanation, args.samples)
            if reasoning and reasoning.strip():
                total_with_reasoning += 1
                scan_field(reasoning_stats, str(q.id), reasoning, args.samples)

        report = {
            "scope": "approved only" if not args.all_statuses else "all statuses",
            "status_breakdown": counts,
            "total_questions_audited": total_questions,
            "total_options_audited": total_options,
            "total_with_explanation": total_with_explanation,
            "total_with_reasoning": total_with_reasoning,
            "question_type_breakdown": dict(question_type_counts),
            "fields": {},
        }
        for stats in (stem_stats, option_stats, explanation_stats, reasoning_stats):
            report["fields"][stats.field] = {
                "total_nonempty": stats.total_nonempty,
                "pattern_hit_counts": dict(stats.pattern_hits),
                "long_unbroken_paragraph_count": stats.long_unbroken,
                "samples": stats.samples,
            }

        OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
        OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        logger.info("Wrote %s", OUT_JSON)

        logger.info("\n=== SUMMARY (%s) ===", report["scope"])
        logger.info("Questions audited: %d | Options: %d | With explanation: %d | With reasoning: %d",
                     total_questions, total_options, total_with_explanation, total_with_reasoning)
        for stats in (stem_stats, option_stats, explanation_stats, reasoning_stats):
            logger.info("\n-- %s (non-empty: %d) --", stats.field, stats.total_nonempty)
            for label, _pattern, desc in PATTERNS:
                hit = stats.pattern_hits.get(label, 0)
                if hit:
                    logger.info("  %-28s %6d  (%s)", label, hit, desc)
            if stats.long_unbroken:
                logger.info("  %-28s %6d  (no line break, > %d chars)", "long_unbroken_paragraph", stats.long_unbroken, LONG_PARAGRAPH_CHARS)

        return 0
    finally:
        db.rollback()  # read-only transaction; nothing to commit, ever
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
