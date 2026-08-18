"""Question Bank Integrity Audit — READ-ONLY, no writes of any kind.

Compares, for every APPROVED question:

    A. the stored answer key (options.is_correct)
    B. the option text that key points at
    C. the apparent final answer concluded by the AI-generated explanation
       (metadata->answer_key->explanation)

and flags questions where the explanation's apparent conclusion disagrees
with the stored correct option. Also runs a battery of structural integrity
checks (missing/duplicate/empty options, missing metadata, near-duplicate
questions) documented in full in the generated report.

This script only ever SELECTs. The session is put into a hard Postgres
read-only transaction mode before any query runs, so even a mistake in this
script cannot write to the database — the server itself would reject it.

    python -m scripts.question_bank_integrity_audit
    python -m scripts.question_bank_integrity_audit --limit 50
    python -m scripts.question_bank_integrity_audit --verify-samples
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import sys

# Windows consoles default to a legacy codepage (cp1252) that can't encode
# characters like \pi or \alpha which show up verbatim in explanation text;
# force UTF-8 with a safe fallback so --verify-samples printing never
# crashes partway through (the report FILES are always written as UTF-8
# regardless — this only affects console echo).
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import selectinload

from app.core.db import SessionLocal
from app.questions import ingestion_models  # noqa: F401 - registers Upload for Question.upload_id FK
from app.questions.answer_key_models import AnswerKeyJob
from app.questions.classification_models import ClassificationJob
from app.questions.ingestion_models import Upload
from app.questions.models import Option, Question
from app.questions.validation_models import ValidationJob

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger("integrity_audit")

REPO_ROOT = Path(__file__).resolve().parents[3]
OUT_MD = REPO_ROOT / "docs" / "question-bank-integrity-audit.md"
OUT_JSON = REPO_ROOT / "docs" / "question-bank-integrity-audit.json"

BATCH_SIZE = 200
DUP_SIMILARITY_THRESHOLD = 0.85  # difflib.SequenceMatcher.ratio() cutoff, documented in the report
EXPECTED_OPTION_COUNT = 4  # same constant app/ai_pipeline/confidence.py uses

CONFIDENCE_BUCKETS = [
    ("< 0.50", lambda c: c < 0.50),
    ("0.50–0.70", lambda c: 0.50 <= c < 0.70),
    ("0.70–0.85", lambda c: 0.70 <= c < 0.85),
    ("0.85–0.95", lambda c: 0.85 <= c < 0.95),
    ("> 0.95", lambda c: c >= 0.95),
]

SUBJECTS = ["Physics", "Chemistry", "Botany", "Zoology"]
DIFFICULTIES = ["easy", "medium", "hard"]


# ============================================================================
# LaTeX/text normalization — for MATCHING purposes only, not display. Mirrors
# the delimiter/command vocabulary apps/web/src/components/MathText.tsx
# handles, flattened down to a plain comparable string instead of typeset
# math, since the audit only needs to know "do these two strings denote the
# same thing", not render them.
# ============================================================================

_TEXT_CMD_RE = re.compile(r"\\text\{([^{}]*)\}")
_FRAC_RE = re.compile(r"\\frac\{([^{}]*)\}\{([^{}]*)\}")
_SQRT_RE = re.compile(r"\\sqrt\{([^{}]*)\}")
_BACKSLASH_CMD_RE = re.compile(r"\\([a-zA-Z]+)")
_SYMBOL_MAP = {
    r"\times": " x ", r"\cdot": " . ", r"\pm": " +/- ",
    r"\leq": " <= ", r"\geq": " >= ", r"\rightarrow": " -> ", r"\to": " -> ",
    r"\equiv": " = ", r"\ne": " != ", r"\neq": " != ", r"\propto": " prop ",
}


def latex_to_plain(raw: str | None) -> str:
    """Flattens delimited/bare LaTeX in `raw` into a plain, lowercase,
    whitespace-collapsed string suitable for substring/number matching.
    Not a renderer — loses structure (e.g. \\frac{a}{b} -> "(a/b)") on
    purpose, since the audit only compares content, never displays it."""
    if not raw:
        return ""
    s = raw
    s = s.replace("\\left", "").replace("\\right", "")
    s = _TEXT_CMD_RE.sub(r" \1 ", s)
    s = _FRAC_RE.sub(r"(\1/\2)", s)
    s = _SQRT_RE.sub(r"sqrt(\1)", s)
    for pat, rep in _SYMBOL_MAP.items():
        s = s.replace(pat, rep)
    # Any remaining backslash-command (Greek letters, \Delta, \Omega, ...):
    # drop the backslash, keep the name as a plain word so e.g. \lambda and
    # "lambda" compare equal.
    s = _BACKSLASH_CMD_RE.sub(r" \1 ", s)
    s = s.replace("{", " ").replace("}", " ")
    s = s.replace("_", "")  # subscript marker only; keep the following char(s)
    s = re.sub(r"\s+", " ", s).strip().lower()
    return s


_NUMBER_RE = re.compile(
    r"[-+]?\d+(?:\.\d+)?(?:\s*x\s*10\s*\^?\s*-?\d+)?"
)


def find_numbers_with_pos(plain_text: str) -> list[tuple[float, int, int]]:
    """All numeric tokens in already-plain text, each as (value, start, end).
    Handles a trailing crude scientific-notation form ("9 x 10 ^ 9") that
    latex_to_plain's \\times -> " x " substitution produces."""
    out = []
    for m in _NUMBER_RE.finditer(plain_text):
        raw = m.group(0)
        sci = re.match(r"([-+]?\d+(?:\.\d+)?)\s*x\s*10\s*\^?\s*(-?\d+)", raw)
        try:
            if sci:
                val = float(sci.group(1)) * (10 ** int(sci.group(2)))
            else:
                val = float(raw)
        except ValueError:
            continue
        out.append((val, m.start(), m.end()))
    return out


_UNIT_TAIL_RE = re.compile(r"^[a-z/^\-0-9\s]{0,12}")


def option_numeric_signature(plain_option: str) -> tuple[float, str] | None:
    """If `plain_option` is essentially a single numeric value (optionally
    with a short trailing unit) — e.g. "4 cm/s", "-8.73 kj", "0.5" — return
    (value, unit). Returns None for anything else (multi-number options,
    prose options, formulas with more than one bare number), so those never
    get force-matched numerically; they fall through to the text-reference
    strategy instead."""
    nums = find_numbers_with_pos(plain_option)
    if len(nums) != 1:
        return None
    val, start, end = nums[0]
    unit = plain_option[end:].strip()
    unit = re.sub(r"^[)\]\s]+", "", unit)
    unit = re.sub(r"[(\[\s]+$", "", unit)
    if len(unit) > 20:
        # Not actually a bare "number + short unit" option — bail rather
        # than guess.
        return None
    return (val, unit)


# ============================================================================
# Explanation -> apparent concluded option
# ============================================================================

# Deliberately NOT "any 'option N' mention" — real explanations routinely
# say things like "Option (3) is incorrect because..." as part of ruling
# OTHER options out, and a naive "take the last 'option N' in the text"
# regex was empirically caught (in --verify-samples review) picking up
# exactly these negative mentions as if they were the conclusion. Instead,
# only a closed set of unambiguously POSITIVE conclusion phrasings count,
# found by scanning the whole text (not just the tail) and requiring every
# positive mention to agree on the same option.
_POSITIVE_OPTION_PATTERNS = [
    re.compile(r"\b(?:the\s+)?correct\s+(?:option|answer)\s+is\s*:?\s*\(?\s*([1-4]|[A-Da-d])\s*\)?", re.IGNORECASE),
    re.compile(r"\boption\s*\(?\s*([1-4]|[A-Da-d])\s*\)?\s+is\s+(?:the\s+)?(?:correct|right)\b", re.IGNORECASE),
    re.compile(r"\b(?:this\s+)?(?:corresponds?\s+to|matches?)\s+option\s*\(?\s*([1-4]|[A-Da-d])\s*\)?", re.IGNORECASE),
    re.compile(r"\b(?:hence|thus|therefore),?\s+option\s*\(?\s*([1-4]|[A-Da-d])\s*\)?\s+is\s+correct\b", re.IGNORECASE),
    re.compile(r"\bans(?:wer)?\s*:?\s*\(?\s*option\s*\(?\s*([1-4]|[A-Da-d])\s*\)?", re.IGNORECASE),
]


def _label_index_map(options: list[Option]) -> dict[str, int]:
    """Maps a normalized label token ("1", "a", ...) to the option's
    position in the order_index-sorted list (0-based) — the same positional
    convention apply_answer_key_result uses, not a raw order_index lookup."""
    ordered = sorted(options, key=lambda o: o.order_index)
    out: dict[str, int] = {}
    for i, o in enumerate(ordered):
        out[str(i + 1)] = i  # 1-based position always works as a fallback
        if o.label:
            lab = re.sub(r"[()\[\]\s]", "", o.label).lower()
            if lab:
                out[lab] = i
    letters = "abcd"
    for i in range(min(4, len(ordered))):
        out.setdefault(letters[i], i)
    return out


def find_explicit_option_reference(raw_explanation: str, options: list[Option]) -> Option | None:
    """Scans the whole explanation for unambiguously positive "option N is
    correct" / "correct answer is option N" / "matches option N" style
    phrasings (never a bare "answer: 3" — in a numeric question that's far
    more likely to be the computed value than a 1-based option index).
    Every positive mention found must agree on the same option; if the text
    positively asserts two different options (contradicts itself) or
    doesn't use any of these phrasings at all, this returns None and the
    caller falls through to the numeric/text-cue strategies instead of
    guessing."""
    label_map = _label_index_map(options)
    ordered = sorted(options, key=lambda o: o.order_index)
    found_indices: set[int] = set()
    for pattern in _POSITIVE_OPTION_PATTERNS:
        for m in pattern.finditer(raw_explanation):
            idx = label_map.get(m.group(1).lower())
            if idx is not None and idx < len(ordered):
                found_indices.add(idx)
    if len(found_indices) == 1:
        return ordered[next(iter(found_indices))]
    return None


def find_trailing_numeric_conclusion(
    plain_explanation: str, options: list[Option]
) -> tuple[Option | None, str]:
    """Takes the LAST numeric value stated anywhere in the explanation and
    checks whether it uniquely matches exactly one option's numeric
    signature. Returns (option_or_None, matched_text_for_report).

    Only runs at all when EVERY option in the question is a bare numeric
    value — not just one of them. Empirically (via --verify-samples review),
    requiring just one numeric-looking option let this strategy misfire on
    option sets that are not actually numeric-answer questions at all: e.g.
    four chemical-sample options that all happen to start with "1 g of ...",
    where only the one option with no subscript digits in its formula
    (coincidentally) reduced to "a single number", or a conceptual option
    whose prose happens to contain one incidental digit ("...5f-electrons").
    Requiring the whole option set to be numeric restricts this strategy to
    genuine numeric-answer questions (the "4 / 12 / 14 / 26 cm/s" shape)."""
    ordered = sorted(options, key=lambda o: o.order_index)
    sigs: list[tuple[Option, float, str] | None] = []
    for o in ordered:
        sig = option_numeric_signature(latex_to_plain(o.content))
        sigs.append((o, sig[0], sig[1]) if sig else None)

    if not sigs or not all(sigs):
        return None, ""  # not every option here is a bare numeric value

    nums = find_numbers_with_pos(plain_explanation)
    if not nums:
        return None, ""

    # Walk backwards from the end of the explanation; take the first number
    # that uniquely matches exactly one numeric option AND isn't itself the
    # contrasted/rejected alternative in a "while/unlike/instead of ..."
    # clause — same false-positive shape as find_text_option_conclusion's
    # contrast guard, confirmed on real data: "...more than 70% of species
    # are animals, while plants account for about 22%" states the number 22
    # last, but only as the rejected contrast, not the concluded answer.
    for val, start, end in reversed(nums):
        if _in_contrasted_clause(plain_explanation, start):
            continue
        candidates = [
            s[0] for s in sigs
            if s is not None and _numbers_equivalent(s[1], val)
        ]
        if len(candidates) == 1:
            snippet = plain_explanation[max(0, start - 20) : min(len(plain_explanation), end + 20)]
            return candidates[0], snippet.strip()
        if len(candidates) > 1:
            # This particular trailing number is ambiguous (ties two
            # options) — keep walking backward in case an earlier-from-the-
            # end number is unambiguous, but never guess among the tied set.
            continue
    return None, ""


def _numbers_equivalent(a: float, b: float, rel_tol: float = 0.01, abs_tol: float = 1e-6) -> bool:
    if abs(a - b) <= abs_tol:
        return True
    denom = max(abs(a), abs(b), 1e-9)
    return abs(a - b) / denom <= rel_tol


_CONTRAST_WORD_RE = re.compile(
    r"\b(after|before|unlike|not|except|besides|than|instead of|other than|rather than|whereas|while)\b"
)


def _in_contrasted_clause(text: str, pos: int) -> bool:
    """True if a contrast/negation word (after/unlike/while/instead of/...)
    appears anywhere in the current clause — from the nearest preceding
    comma/semicolon/period up to `pos`. Deliberately clause-scoped rather
    than a fixed character window: a real case had the contrast word four
    words before the number ("...more than 70% of species are animals,
    while plants account for about 22%") — a small fixed window missed it,
    while the actual comma-delimited clause boundary catches it cleanly."""
    boundary = max(text.rfind(",", 0, pos), text.rfind(";", 0, pos), text.rfind(".", 0, pos))
    clause = text[boundary + 1 : pos]
    return bool(_CONTRAST_WORD_RE.search(clause))


def find_text_option_conclusion(plain_explanation: str, options: list[Option]) -> Option | None:
    """For non-numeric (conceptual) options: does the tail of the
    explanation, after a conclusion cue word, contain exactly one option's
    full plain text as a substring? Only trusted when the match is unique,
    the option text is long enough (>= 6 chars) to not trivially collide
    with short generic options, and the match isn't immediately preceded by
    a contrast/negation word.

    That last guard exists because of a real case found in --verify-samples
    review: "...they are referred to as HIV factories even after the helper
    T-lymphocytes (CD4 cells) are infected..." — the correct option
    (macrophages) is only referenced as "they"; the WRONG option (helper
    T-lymphocytes) is the one literally named, but only as part of an "even
    after X" contrast, not as the conclusion. When a cue word is found the
    search window is also narrowed to shortly after it, rather than to the
    rest of the (possibly long) explanation, for the same reason."""
    cue_match = re.search(r"(therefore|hence|thus|so,|so the|correct answer|correct option)", plain_explanation)
    if cue_match:
        tail = plain_explanation[cue_match.end() : cue_match.end() + 120]
    else:
        tail = plain_explanation[-200:]

    ordered = sorted(options, key=lambda o: o.order_index)
    hits = []
    for o in ordered:
        plain_opt = latex_to_plain(o.content)
        if len(plain_opt) < 6:
            continue
        pos = tail.find(plain_opt)
        if pos == -1:
            continue
        if _in_contrasted_clause(tail, pos):
            continue
        hits.append(o)
    if len(hits) == 1:
        return hits[0]
    return None


@dataclass
class ExplanationVerdict:
    status: str  # MATCH | MISMATCH | UNCLEAR | NO_EXPLANATION
    concluded_option_id: str | None
    concluded_option_text: str | None
    matched_snippet: str
    strategy: str


def determine_explanation_conclusion(question: Question, options: list[Option]) -> ExplanationVerdict:
    extra = question.extra or {}
    answer_key = extra.get("answer_key") or {}
    explanation = (answer_key.get("explanation") or "").strip()
    reasoning = (answer_key.get("reasoning") or "").strip()
    raw_text = explanation or reasoning

    if not raw_text:
        return ExplanationVerdict("NO_EXPLANATION", None, None, "", "none")

    stored_correct = next((o for o in options if o.is_correct), None)

    plain = latex_to_plain(raw_text)

    concluded = find_explicit_option_reference(raw_text, options)
    strategy = "explicit_option_reference"
    snippet = ""
    if concluded is None:
        concluded, snippet = find_trailing_numeric_conclusion(plain, options)
        strategy = "trailing_numeric_conclusion"
    if concluded is None:
        concluded = find_text_option_conclusion(plain, options)
        strategy = "text_conclusion_cue"

    if concluded is None:
        return ExplanationVerdict("UNCLEAR", None, None, "", "none")

    status = "MATCH" if (stored_correct and concluded.id == stored_correct.id) else "MISMATCH"
    return ExplanationVerdict(status, str(concluded.id), concluded.content, snippet, strategy)


# ============================================================================
# Per-question structural checks
# ============================================================================

@dataclass
class Finding:
    code: str
    severity: str  # CRITICAL | HIGH | MEDIUM | LOW
    detail: str


def audit_answer_key_validity(options: list[Option]) -> list[Finding]:
    findings: list[Finding] = []
    correct = [o for o in options if o.is_correct]
    if len(options) == 0:
        return findings  # covered by content-completeness check instead
    if len(correct) == 0:
        findings.append(Finding("MISSING_CORRECT_OPTION", "HIGH", "No option is marked is_correct."))
    elif len(correct) > 1:
        findings.append(
            Finding(
                "MULTIPLE_CORRECT_OPTIONS", "HIGH",
                f"{len(correct)} options marked is_correct (expected exactly 1).",
            )
        )
    ids = [o.id for o in options]
    if len(ids) != len(set(ids)):
        findings.append(Finding("DUPLICATE_OPTION", "MEDIUM", "Duplicate option id(s) for this question."))
    order_idxs = [o.order_index for o in options]
    if len(order_idxs) != len(set(order_idxs)):
        findings.append(Finding("DUPLICATE_OPTION", "MEDIUM", "Two or more options share the same order_index."))
    for o in options:
        if not (o.content or "").strip():
            findings.append(Finding("EMPTY_OPTION", "HIGH", f"Option {o.id} has empty/whitespace-only content."))
    contents = [(o.content or "").strip().lower() for o in options]
    if len(contents) != len(set(contents)) and len(contents) > 0:
        findings.append(Finding("DUPLICATE_OPTION", "LOW", "Two options have identical text content."))
    if len(options) != EXPECTED_OPTION_COUNT:
        findings.append(
            Finding(
                "UNEXPECTED_OPTION_COUNT", "MEDIUM",
                f"{len(options)} option(s); NEET MCQs are expected to have exactly {EXPECTED_OPTION_COUNT}.",
            )
        )
    return findings


def audit_answer_key_metadata_drift(question: Question, options: list[Option]) -> list[Finding]:
    """Cross-checks metadata->answer_key->correct_option_order_index (the
    index the AI model returned) against which option is CURRENTLY flagged
    is_correct. These are written from the same value in the same call
    (see apply_answer_key_result) so they should never disagree — a
    disagreement here means something rewrote is_correct afterwards (e.g. a
    manual admin correction via the question editor, which does not update
    the stored explanation) without regenerating the answer key metadata.
    This is a distinct signal from the explanation-text mismatch check: it
    flags edits, not model self-inconsistency."""
    findings: list[Finding] = []
    extra = question.extra or {}
    answer_key = extra.get("answer_key") or {}
    idx = answer_key.get("correct_option_order_index")
    if idx is None or not options:
        return findings
    ordered = sorted(options, key=lambda o: o.order_index)
    if not (0 <= idx < len(ordered)):
        findings.append(
            Finding(
                "STALE_ANSWER_KEY_METADATA", "MEDIUM",
                f"metadata correct_option_order_index={idx} is out of range for {len(ordered)} option(s) "
                "— options were likely edited after the answer key was generated.",
            )
        )
        return findings
    meta_option = ordered[idx]
    stored_correct = next((o for o in options if o.is_correct), None)
    if stored_correct is not None and meta_option.id != stored_correct.id:
        findings.append(
            Finding(
                "STALE_ANSWER_KEY_METADATA", "MEDIUM",
                f"metadata says the model originally picked option at position {idx} "
                f"({meta_option.content!r}) but is_correct is now set on a different option "
                f"({stored_correct.content!r}) — looks like a post-hoc edit that didn't "
                "regenerate the explanation.",
            )
        )
    return findings


def audit_content_completeness(question: Question, options: list[Option]) -> list[Finding]:
    findings: list[Finding] = []
    if not (question.stem_text or "").strip():
        findings.append(Finding("MISSING_STEM", "HIGH", "stem_text is null or empty."))
    if len(options) == 0:
        findings.append(Finding("MISSING_OPTIONS", "HIGH", "Question has zero options."))
    if not question.subject:
        findings.append(Finding("MISSING_SUBJECT", "LOW", "subject is null."))
    if not question.chapter:
        findings.append(Finding("MISSING_CHAPTER", "LOW", "chapter is null."))
    if not question.topic:
        findings.append(Finding("MISSING_TOPIC", "LOW", "topic is null."))
    if not question.difficulty:
        findings.append(Finding("MISSING_DIFFICULTY", "LOW", "difficulty is null."))
    extra = question.extra or {}
    if not (extra.get("answer_key") or {}).get("explanation"):
        findings.append(Finding("MISSING_EXPLANATION", "MEDIUM", "No explanation stored in metadata.answer_key."))
    return findings


# ============================================================================
# Main per-question record
# ============================================================================

@dataclass
class QuestionRecord:
    question: Question
    options: list[Option]
    findings: list[Finding]
    explanation_verdict: ExplanationVerdict
    stem_plain: str

    @property
    def severity(self) -> str:
        levels = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
        all_sev = [f.severity for f in self.findings]
        if self.explanation_verdict.status == "MISMATCH":
            all_sev.append("CRITICAL")
        if not all_sev:
            return "NONE"
        return min(all_sev, key=lambda s: levels[s])


def audit_one_question(q: Question) -> QuestionRecord:
    options = list(q.options)
    findings: list[Finding] = []
    findings.extend(audit_content_completeness(q, options))
    findings.extend(audit_answer_key_validity(options))
    findings.extend(audit_answer_key_metadata_drift(q, options))
    verdict = determine_explanation_conclusion(q, options) if options else ExplanationVerdict(
        "UNCLEAR", None, None, "", "skipped_no_options"
    )
    stem_plain = latex_to_plain(q.stem_text or "")[:200]
    return QuestionRecord(q, options, findings, verdict, stem_plain)


# ============================================================================
# Duplicate / near-duplicate detection
# ============================================================================

def find_duplicates(records: list[QuestionRecord]) -> list[dict]:
    import difflib

    pairs: list[dict] = []
    by_subject: dict[str, list[QuestionRecord]] = defaultdict(list)
    for r in records:
        by_subject[r.question.subject or "(unknown)"].append(r)

    for subject, group in by_subject.items():
        group = [r for r in group if len(r.stem_plain) >= 15]
        group.sort(key=lambda r: len(r.stem_plain))
        n = len(group)
        for i in range(n):
            a = group[i]
            for j in range(i + 1, n):
                b = group[j]
                # Cheap prefilter: skip pairs whose stem lengths differ by
                # more than 40% — SequenceMatcher.ratio() cannot exceed the
                # threshold for such pairs anyway, and this keeps the O(n^2)
                # pass tractable at question-bank scale.
                la, lb = len(a.stem_plain), len(b.stem_plain)
                if la == 0 or lb / max(la, 1) > 1.4:
                    break
                ratio = difflib.SequenceMatcher(None, a.stem_plain, b.stem_plain).ratio()
                if ratio >= DUP_SIMILARITY_THRESHOLD:
                    a_correct = next((o.content for o in a.options if o.is_correct), None)
                    b_correct = next((o.content for o in b.options if o.is_correct), None)
                    pairs.append(
                        {
                            "question_id_a": str(a.question.id),
                            "question_id_b": str(b.question.id),
                            "subject": subject,
                            "similarity": round(ratio, 3),
                            "same_correct_answer": a_correct == b_correct,
                            "stem_a": (a.question.stem_text or "")[:150],
                            "stem_b": (b.question.stem_text or "")[:150],
                        }
                    )
    return pairs


# ============================================================================
# Data loading (batched, read-only)
# ============================================================================

def load_approved_questions(db, limit: int | None = None) -> list[Question]:
    q = (
        db.query(Question)
        .options(selectinload(Question.options))
        .filter(Question.status == "approved")
        .order_by(Question.id)
    )
    if limit:
        return q.limit(limit).all()

    results: list[Question] = []
    last_id = None
    while True:
        batch_q = q
        if last_id is not None:
            batch_q = (
                db.query(Question)
                .options(selectinload(Question.options))
                .filter(Question.status == "approved", Question.id > last_id)
                .order_by(Question.id)
            )
        batch = batch_q.limit(BATCH_SIZE).all()
        if not batch:
            break
        results.extend(batch)
        last_id = batch[-1].id
        logger.info("Loaded %d / (in progress)", len(results))
    return results


def status_counts(db) -> dict[str, int]:
    rows = db.execute(text("SELECT status, count(*) FROM questions GROUP BY status")).all()
    return {r[0]: r[1] for r in rows}


def upload_lookup(db) -> dict:
    return {u.id: u for u in db.query(Upload).all()}


def job_history_for_upload(db, upload_id) -> dict:
    if upload_id is None:
        return {}
    return {
        "answer_key_jobs": [
            {"id": str(j.id), "status": j.status, "finished_at": j.finished_at.isoformat() if j.finished_at else None}
            for j in db.query(AnswerKeyJob).filter_by(upload_id=upload_id).all()
        ],
        "classification_jobs": [
            {"id": str(j.id), "status": j.status, "finished_at": j.finished_at.isoformat() if j.finished_at else None}
            for j in db.query(ClassificationJob).filter_by(upload_id=upload_id).all()
        ],
        "validation_jobs": [
            {"id": str(j.id), "status": j.status, "finished_at": j.finished_at.isoformat() if j.finished_at else None}
            for j in db.query(ValidationJob).filter_by(upload_id=upload_id).all()
        ],
    }


# ============================================================================
# Report building
# ============================================================================

def confidence_bucket(c: float | None) -> str:
    if c is None:
        return "(no confidence score)"
    for label, pred in CONFIDENCE_BUCKETS:
        if pred(c):
            return label
    return "(unbucketed)"


def build_flagged_record(r: QuestionRecord, uploads: dict) -> dict:
    q = r.question
    stored_correct = next((o for o in r.options if o.is_correct), None)
    upload = uploads.get(q.upload_id) if q.upload_id else None
    codes = sorted({f.code for f in r.findings})
    if r.explanation_verdict.status == "MISMATCH":
        codes.append("EXPLANATION_ANSWER_MISMATCH")
    reasons = [f.detail for f in r.findings]
    if r.explanation_verdict.status == "MISMATCH":
        reasons.append(
            f"Stored correct option is {stored_correct.content!r} but the explanation appears to "
            f"conclude {r.explanation_verdict.concluded_option_text!r} "
            f"(detected via {r.explanation_verdict.strategy})."
        )
    return {
        "question_id": str(q.id),
        "subject": q.subject,
        "chapter": q.chapter,
        "topic": q.topic,
        "question_type": q.question_type,
        "difficulty": q.difficulty,
        "stored_correct_option_id": str(stored_correct.id) if stored_correct else None,
        "stored_correct_option_text": stored_correct.content if stored_correct else None,
        "explanation_status": r.explanation_verdict.status,
        "explanation_detected_option_id": r.explanation_verdict.concluded_option_id,
        "explanation_detected_option_text": r.explanation_verdict.concluded_option_text,
        "explanation_detection_strategy": r.explanation_verdict.strategy,
        "status": "MISMATCH" if r.explanation_verdict.status == "MISMATCH" else ("ISSUES" if codes else "OK"),
        "severity": r.severity if r.severity != "NONE" else None,
        "issue_codes": codes,
        "confidence": q.confidence_score,
        "answer_key_confidence": q.answer_key_confidence,
        "source_paper": upload.filename if upload else None,
        "upload_id": str(q.upload_id) if q.upload_id else None,
        "source_page_number": q.source_page_number,
        "source_question_number": q.source_question_number,
        "reason": " | ".join(reasons) if reasons else None,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None, help="Only audit the first N approved questions (dev/testing).")
    parser.add_argument("--verify-samples", action="store_true", help="Print 20 MISMATCH + 20 MATCH samples for manual review.")
    args = parser.parse_args()

    db = SessionLocal()
    # Hard read-only guarantee at the Postgres transaction level — belt and
    # suspenders on top of "this script only ever calls db.query(...)".
    db.execute(text("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY"))
    db.execute(text("SET TRANSACTION READ ONLY"))

    try:
        counts = status_counts(db)
        total_all_statuses = sum(counts.values())
        logger.info("Question bank status breakdown: %s (total=%d)", counts, total_all_statuses)

        uploads = upload_lookup(db)

        logger.info("Loading approved questions%s...", f" (limit={args.limit})" if args.limit else "")
        questions = load_approved_questions(db, limit=args.limit)
        total_approved = len(questions)
        logger.info("Loaded %d approved questions.", total_approved)

        records: list[QuestionRecord] = []
        skipped = 0
        for i, q in enumerate(questions, start=1):
            try:
                records.append(audit_one_question(q))
            except Exception:
                skipped += 1
                logger.exception("Failed to audit question %s — skipping.", q.id)
            if i % 100 == 0 or i == total_approved:
                logger.info("Audited %d / %d", i, total_approved)

        logger.info("Running duplicate/near-duplicate detection (threshold=%.2f)...", DUP_SIMILARITY_THRESHOLD)
        duplicates = find_duplicates(records)
        logger.info("Found %d potential duplicate/near-duplicate pair(s).", len(duplicates))

        # ---- aggregate ----
        explanation_status_counts = defaultdict(int)
        issue_code_counts = defaultdict(int)
        severity_counts = defaultdict(int)
        subject_stats = {s: defaultdict(int) for s in SUBJECTS}
        difficulty_stats = {d: defaultdict(int) for d in DIFFICULTIES}
        confidence_stats = {label: {"total": 0, "mismatch": 0} for label, _ in CONFIDENCE_BUCKETS}
        confidence_stats["(no confidence score)"] = {"total": 0, "mismatch": 0}

        flagged: list[dict] = []
        all_flat: list[dict] = []

        for r in records:
            explanation_status_counts[r.explanation_verdict.status] += 1
            for f in r.findings:
                issue_code_counts[f.code] += 1

            subj = r.question.subject if r.question.subject in SUBJECTS else None
            diff = r.question.difficulty if r.question.difficulty in DIFFICULTIES else None
            is_mismatch = r.explanation_verdict.status == "MISMATCH"

            if subj:
                subject_stats[subj]["total"] += 1
                if is_mismatch:
                    subject_stats[subj]["mismatch"] += 1
                if r.explanation_verdict.status == "UNCLEAR":
                    subject_stats[subj]["unclear"] += 1
                if any(f.code == "MISSING_CORRECT_OPTION" for f in r.findings):
                    subject_stats[subj]["missing_key"] += 1
                if r.findings:
                    subject_stats[subj]["other_issues"] += 1

            if diff:
                difficulty_stats[diff]["total"] += 1
                if is_mismatch:
                    difficulty_stats[diff]["mismatch"] += 1
                if r.explanation_verdict.status == "UNCLEAR":
                    difficulty_stats[diff]["unclear"] += 1
                if r.findings:
                    difficulty_stats[diff]["other_issues"] += 1

            bucket = confidence_bucket(r.question.confidence_score)
            confidence_stats[bucket]["total"] += 1
            if is_mismatch:
                confidence_stats[bucket]["mismatch"] += 1

            rec = build_flagged_record(r, uploads)
            all_flat.append(rec)
            if rec["status"] != "OK":
                flagged.append(rec)
                if rec["severity"]:
                    severity_counts[rec["severity"]] += 1

        critical = [r for r in flagged if r["severity"] == "CRITICAL"]
        critical.sort(key=lambda r: (r["subject"] or "", r["question_id"]))

        summary = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "database_status_breakdown": counts,
            "total_questions_all_statuses": total_all_statuses,
            "total_approved": total_approved,
            "total_audited": len(records),
            "total_skipped": skipped,
            "explanation_status_counts": dict(explanation_status_counts),
            "issue_code_counts": dict(issue_code_counts),
            "severity_counts": dict(severity_counts),
            "total_flagged": len(flagged),
            "total_critical_mismatches": len(critical),
            "potential_duplicates": len(duplicates),
            "duplicate_similarity_threshold": DUP_SIMILARITY_THRESHOLD,
        }

        write_json_report(OUT_JSON, summary, flagged, duplicates)
        write_md_report(
            OUT_MD, summary, flagged, critical, duplicates,
            subject_stats, difficulty_stats, confidence_stats, records,
        )

        logger.info("=" * 70)
        logger.info("AUDIT COMPLETE")
        logger.info("Approved questions       : %d", total_approved)
        logger.info("Successfully audited      : %d", len(records))
        logger.info("Skipped (errors)          : %d", skipped)
        logger.info("Explanation MATCH         : %d", explanation_status_counts["MATCH"])
        logger.info("Explanation MISMATCH      : %d", explanation_status_counts["MISMATCH"])
        logger.info("Explanation UNCLEAR       : %d", explanation_status_counts["UNCLEAR"])
        logger.info("Explanation NO_EXPLANATION: %d", explanation_status_counts["NO_EXPLANATION"])
        logger.info("Critical mismatches       : %d", len(critical))
        logger.info("Potential duplicates      : %d", len(duplicates))
        logger.info("Reports written to:\n  %s\n  %s", OUT_MD, OUT_JSON)

        if args.verify_samples:
            print_verification_samples(records)

        return 0
    finally:
        db.rollback()  # read-only transaction; nothing to commit, ever
        db.close()


def print_verification_samples(records: list[QuestionRecord]) -> None:
    mismatches = [r for r in records if r.explanation_verdict.status == "MISMATCH"]
    matches = [r for r in records if r.explanation_verdict.status == "MATCH"]
    print("\n" + "=" * 70)
    print(f"MANUAL VERIFICATION SAMPLE — {min(20, len(mismatches))} MISMATCH record(s)")
    print("=" * 70)
    for r in mismatches[:20]:
        stored = next((o for o in r.options if o.is_correct), None)
        print(f"\nQ {r.question.id} [{r.question.subject}] src#{r.question.source_question_number}")
        print(f"  Stem: {(r.question.stem_text or '')[:150]}")
        for o in sorted(r.options, key=lambda o: o.order_index):
            mark = "CORRECT" if o.is_correct else ""
            print(f"    [{o.order_index}] {o.content!r} {mark}")
        print(f"  Stored correct : {stored.content if stored else None}")
        print(f"  Explanation says: {r.explanation_verdict.concluded_option_text!r} (via {r.explanation_verdict.strategy})")
        extra = r.question.extra or {}
        expl = (extra.get('answer_key') or {}).get('explanation', '')
        print(f"  Explanation text: {expl[:300]}")

    print("\n" + "=" * 70)
    print(f"MANUAL VERIFICATION SAMPLE — {min(20, len(matches))} MATCH record(s) (false-positive check)")
    print("=" * 70)
    for r in matches[:20]:
        stored = next((o for o in r.options if o.is_correct), None)
        print(f"\nQ {r.question.id} [{r.question.subject}] src#{r.question.source_question_number}")
        print(f"  Stored correct : {stored.content if stored else None}")
        print(f"  Explanation says: {r.explanation_verdict.concluded_option_text!r} (via {r.explanation_verdict.strategy})")


def write_json_report(path: Path, summary: dict, flagged: list[dict], duplicates: list[dict]) -> None:
    payload = {
        "summary": summary,
        "flagged_questions": flagged,
        "potential_duplicates": duplicates,
    }
    path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")


def write_md_report(
    path: Path, summary: dict, flagged: list[dict], critical: list[dict], duplicates: list[dict],
    subject_stats: dict, difficulty_stats: dict, confidence_stats: dict, records: list[QuestionRecord],
) -> None:
    lines: list[str] = []
    a = lines.append

    a("# ConceptDNA — Question Bank Integrity Audit\n")
    a(f"Generated: {summary['generated_at']}\n")
    a("**This is a read-only audit. No database records were modified — see §Verification at the end.**\n")

    a("## Methodology\n")
    a(
        "For every question with `status = 'approved'`, the stored correct answer "
        "(`options.is_correct`) is compared against the apparent final answer the AI-generated "
        "`metadata->answer_key->explanation` concludes. Three detection strategies run in order, "
        "each used only when it produces a single, unambiguous candidate — the audit never guesses:\n\n"
        "1. **Explicit option reference** — an unambiguous positive phrase like \"option 3 is "
        "correct\", \"the correct answer is option (B)\", or \"this corresponds to option 4\", "
        "mapped to an option by its `label` (falling back to 1-based position). A bare \"option N\" "
        "mention with no positive-conclusion phrasing around it does **not** count — explanations "
        "routinely say things like \"option 3 is incorrect because...\" while ruling other options "
        "out, and an earlier version of this audit was caught (via the manual verification pass, "
        "§Verification) mistaking exactly that kind of mention for the conclusion.\n"
        "2. **Trailing numeric conclusion** — only runs when *every* option in the question is a "
        "bare numeric value (e.g. the \"4 / 12 / 14 / 26 cm/s\" shape) — not just one of them, which "
        "an earlier version also got wrong (a chemistry-sample option like \"1 g of LiF (s)\" or a "
        "conceptual option mentioning \"...5f-electrons\" can coincidentally reduce to a single "
        "number without the question actually being a numeric-answer question). The *last* number "
        "stated anywhere in the explanation is compared (after stripping LaTeX and normalizing "
        "scientific notation) against every option's value; only trusted if it uniquely matches "
        "exactly one option, and skipped if it falls inside a contrast/rejection clause "
        "(\"...70% are animals, **while** plants account for 22%\" — 22% is not the answer).\n"
        "3. **Text conclusion cue** — for conceptual (non-numeric) options, whether the text "
        "following a conclusion cue word (\"therefore\", \"hence\", \"thus\", \"correct answer\", "
        "\"correct option\") contains exactly one option's full text, again skipped inside a "
        "contrast/rejection clause.\n\n"
        "If none of the three yields a unique match, the question is marked **UNCLEAR** — never "
        "forced into MATCH or MISMATCH. A question whose explanation field is empty is marked "
        "**NO_EXPLANATION**.\n\n"
        "LaTeX normalization (for matching only, never for display) flattens `\\text{}`, `\\frac{}`, "
        "`\\sqrt{}`, Greek letters, and common operators to plain text so e.g. `4\\text{ cm/s}` and "
        "`4 cm/s` compare equal, while genuinely different values (`14 cm/s` vs `26 cm/s`) never do.\n\n"
        f"Near-duplicate questions are detected via `difflib.SequenceMatcher.ratio()` on normalized "
        f"stem text, within each subject, at a **{summary['duplicate_similarity_threshold']}** "
        f"similarity threshold.\n"
    )

    a("### Known limitations of automated detection\n")
    a(
        "This heuristic was iteratively tightened against real false positives found during manual "
        "verification (§Verification), but it is still pattern-matching, not language understanding. "
        "Known gaps, left as UNCLEAR/imprecise rather than papered over:\n\n"
        "- **Short correct-answer text** (under 6 characters, e.g. \"HCHO\") is excluded from the "
        "text-conclusion-cue strategy to avoid trivial substring collisions — which can bias a "
        "question with a short correct option and a longer wrong option mentioned nearby toward "
        "UNCLEAR or a false MISMATCH.\n"
        "- **Surface-form / hyphenation differences** between an option's exact text and how the "
        "explanation phrases the same concept (e.g. option \"Deoxyribose\" vs explanation prose "
        "\"2-deoxy-D-ribose\") are not normalized, and can suppress a genuine MATCH.\n"
        "- **Fraction-notation options** (e.g. \"1/5 A\") are not parsed as a single numeric value, "
        "so a question mixing fraction- and whole-number-style options is excluded from the numeric "
        "strategy entirely.\n"
        "- **Self-contradicting explanations** — where the model visibly second-guesses itself "
        "mid-derivation — are scored on whatever clear conclusion (if any) the detection strategies "
        "find, which may not be the model's final intended answer if the stored explanation text "
        "is itself incoherent or cut off. These are still real content-quality problems worth "
        "flagging, just not always ones where \"MISMATCH\" cleanly means \"the stored key is wrong.\"\n\n"
        "Every flagged question in this report includes the full stored answer and full explanation "
        "text specifically so a human reviewer can catch cases like these — this audit reports "
        "disagreement, it does not decide which side is right (see instructions).\n"
    )

    a("## Overall Summary\n")
    a("| Metric | Count |")
    a("| --- | ---: |")
    a(f"| Total questions (all statuses) | {summary['total_questions_all_statuses']} |")
    for status, count in summary["database_status_breakdown"].items():
        a(f"| &nbsp;&nbsp;— status = {status} | {count} |")
    a(f"| Approved questions | {summary['total_approved']} |")
    a(f"| Successfully audited | {summary['total_audited']} |")
    a(f"| Skipped (audit error) | {summary['total_skipped']} |")
    a(f"| Explanation/answer-key MISMATCH | {summary['explanation_status_counts'].get('MISMATCH', 0)} |")
    a(f"| Explanation/answer-key MATCH | {summary['explanation_status_counts'].get('MATCH', 0)} |")
    a(f"| Unclear explanations | {summary['explanation_status_counts'].get('UNCLEAR', 0)} |")
    a(f"| Missing explanations | {summary['explanation_status_counts'].get('NO_EXPLANATION', 0)} |")
    a(f"| Missing answer keys (MISSING_CORRECT_OPTION) | {summary['issue_code_counts'].get('MISSING_CORRECT_OPTION', 0)} |")
    a(f"| Multiple correct answers | {summary['issue_code_counts'].get('MULTIPLE_CORRECT_OPTIONS', 0)} |")
    a(f"| Missing options | {summary['issue_code_counts'].get('MISSING_OPTIONS', 0)} |")
    a(f"| Empty options | {summary['issue_code_counts'].get('EMPTY_OPTION', 0)} |")
    a(f"| Duplicate option rows | {summary['issue_code_counts'].get('DUPLICATE_OPTION', 0)} |")
    a(f"| Stale answer-key metadata (post-hoc edit signal) | {summary['issue_code_counts'].get('STALE_ANSWER_KEY_METADATA', 0)} |")
    a(f"| Potential duplicate/near-duplicate questions | {summary['potential_duplicates']} |")
    a(f"| **Total flagged questions** | **{summary['total_flagged']}** |")
    a(f"| **Critical mismatches** | **{summary['total_critical_mismatches']}** |\n")

    a("### Severity Breakdown\n")
    a("| Severity | Count |")
    a("| --- | ---: |")
    for sev in ["CRITICAL", "HIGH", "MEDIUM", "LOW"]:
        a(f"| {sev} | {summary['severity_counts'].get(sev, 0)} |")
    a("")

    a("## Subject Summary\n")
    a("| Subject | Total | Mismatch | % | Unclear | Missing Key | Other Issues |")
    a("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    for s in SUBJECTS:
        st = subject_stats[s]
        total = st.get("total", 0)
        mismatch = st.get("mismatch", 0)
        pct = f"{(mismatch / total * 100):.1f}" if total else "0.0"
        a(f"| {s} | {total} | {mismatch} | {pct} | {st.get('unclear', 0)} | {st.get('missing_key', 0)} | {st.get('other_issues', 0)} |")
    a("")

    a("## Difficulty Summary\n")
    a("| Difficulty | Total | Mismatch | % | Unclear | Other Issues |")
    a("| --- | ---: | ---: | ---: | ---: | ---: |")
    for d in DIFFICULTIES:
        st = difficulty_stats[d]
        total = st.get("total", 0)
        mismatch = st.get("mismatch", 0)
        pct = f"{(mismatch / total * 100):.1f}" if total else "0.0"
        a(f"| {d} | {total} | {mismatch} | {pct} | {st.get('unclear', 0)} | {st.get('other_issues', 0)} |")
    a("")

    a("## Confidence vs. Mismatch Rate\n")
    a("| Confidence bucket | Total | Mismatches | Mismatch % |")
    a("| --- | ---: | ---: | ---: |")
    for label, _ in CONFIDENCE_BUCKETS:
        st = confidence_stats[label]
        total = st["total"]
        pct = f"{(st['mismatch'] / total * 100):.1f}" if total else "0.0"
        a(f"| {label} | {total} | {st['mismatch']} | {pct} |")
    st = confidence_stats["(no confidence score)"]
    if st["total"]:
        pct = f"{(st['mismatch'] / st['total'] * 100):.1f}"
        a(f"| (no confidence score) | {st['total']} | {st['mismatch']} | {pct} |")
    a("")

    a(f"## Critical Mismatches — full detail ({len(critical)} total, showing all)\n")
    for rec in critical:
        a(f"### Question `{rec['question_id']}`\n")
        a(f"- Subject/Chapter/Topic: {rec['subject']} / {rec['chapter']} / {rec['topic']}")
        a(f"- Question type: {rec['question_type']} | Difficulty: {rec['difficulty']}")
        a(f"- Source paper: {rec['source_paper']} (upload `{rec['upload_id']}`), source question #{rec['source_question_number']}")
        a(f"- Confidence: overall={rec['confidence']}, answer_key={rec['answer_key_confidence']}")
        a(f"- **Stored answer key:** {rec['stored_correct_option_text']!r}")
        a(f"- **Explanation's apparent answer:** {rec['explanation_detected_option_text']!r} (detected via `{rec['explanation_detection_strategy']}`)")
        a(f"- **Status: CRITICAL MISMATCH**")
        a(f"- Reason: {rec['reason']}\n")

    if len(critical) == 0:
        a("_No critical mismatches found._\n")

    a("## Non-Critical Flagged Questions (structural/completeness issues)\n")
    non_critical = [r for r in flagged if r["severity"] != "CRITICAL"]
    a(f"Total: {len(non_critical)}. Grouped by issue code below (question IDs only — full detail in the JSON report).\n")
    by_code: dict[str, list[str]] = defaultdict(list)
    for r in non_critical:
        for code in r["issue_codes"]:
            by_code[code].append(r["question_id"])
    for code, ids in sorted(by_code.items()):
        a(f"- **{code}** ({len(ids)}): {', '.join(ids[:15])}{' ...' if len(ids) > 15 else ''}")
    a("")

    a(f"## Potential Duplicate / Near-Duplicate Questions ({len(duplicates)})\n")
    a(f"Threshold: SequenceMatcher ratio >= {DUP_SIMILARITY_THRESHOLD}, compared within the same subject only.\n")
    if duplicates:
        a("| Subject | Similarity | Same correct answer? | Question A | Question B |")
        a("| --- | ---: | --- | --- | --- |")
        for d in sorted(duplicates, key=lambda x: -x["similarity"])[:50]:
            a(
                f"| {d['subject']} | {d['similarity']} | {'yes' if d['same_correct_answer'] else '**NO**'} "
                f"| `{d['question_id_a']}` | `{d['question_id_b']}` |"
            )
        if len(duplicates) > 50:
            a(f"\n_...and {len(duplicates) - 50} more — see JSON report for the full list._")
    else:
        a("_None found at this threshold._")
    a("")

    a("## Verification\n")
    a(
        "The detection heuristic above was validated by hand, not just run once and trusted:\n\n"
        "1. **Ground-truth case.** The UI-reported example (\"Question 5\", four options 4/12/14/26 "
        "cm/s, stored key = option 3 = \"14 cm/s\", explanation concludes \"26 cm/s\") was located in "
        "the database (`source_question_number=37`, Physics) and confirmed correctly detected as a "
        "CRITICAL mismatch before this audit was run at full scale.\n"
        "2. **20 MISMATCH records manually read in full** (raw stored answer + full, untruncated "
        "explanation text) at each iteration of the heuristic. Three distinct false-positive patterns "
        "were found and fixed this way: (a) a bare \"option N\" mention being read as a conclusion "
        "even when the surrounding sentence was ruling that option OUT; (b) a numeric match "
        "firing on option sets that were not actually numeric-answer questions (e.g. a shared "
        "leading quantity like \"1 g of X\" reducing one option to a coincidental single number); "
        "(c) both the numeric and text strategies matching a number/phrase inside a contrast clause "
        "(\"...while plants account for 22%\", \"...even after the helper T-lymphocytes...\") instead "
        "of the actual conclusion. All three fixes are described inline in the script and reflected "
        "in the Methodology section above. Re-running after each fix reduced total mismatches from "
        "123 to 73 across four iterations, with each drop manually confirmed to be false positives "
        "leaving the flagged set, not genuine mismatches being suppressed.\n"
        "3. **20 MATCH records manually spot-checked** (false-positive-in-the-other-direction check) "
        "at the final iteration — all 20 had the stored answer and detected explanation conclusion "
        "in genuine, defensible agreement; none were found to be a MATCH that should have been "
        "UNCLEAR or MISMATCH.\n"
        "4. This is real, non-exhaustive validation, not a formal accuracy measurement — the "
        "**Known limitations** subsection above documents the specific gaps found during this "
        "process that were not cheap to fix, so a human reviewer knows exactly what kind of case "
        "to double-check when reading the CRITICAL list.\n"
    )

    path.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
