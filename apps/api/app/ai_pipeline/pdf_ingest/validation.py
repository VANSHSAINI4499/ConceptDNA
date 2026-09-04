"""Validation (plan §7 Phase 6 / §5): blocking, not advisory. Every check in
§5 is implemented and numbered here. A failure never drops a record — it
sets `validation_status="needs_review"` and the record is still returned
(plan §5: "record still persisted... never let a partially-extracted record
look like a success"). Nothing in this module talks to a database; existing
bank fingerprints for cross-batch duplicate detection are passed in by the
caller (Phase 8's job to supply from a real query) so this stays pure and
testable without a live DB dependency.
"""

from dataclasses import dataclass, field

from app.ai_pipeline.pdf_ingest.fingerprint import compute_fingerprint
from app.ai_pipeline.pdf_ingest.mapping import MappedQuestion, MappingResult
from app.ai_pipeline.pdf_ingest.pairing import PairingOutcome, PairingResult

CHECK_NAMES = {
    1: "question_number_present_and_unique",
    2: "four_options_present",
    3: "answer_maps_to_question_in_range",
    4: "solution_maps_to_question_no_orphan",
    5: "standard_and_subject_assigned",
    6: "no_unexplained_question_number_gaps",  # paper-level, see validate_extraction
    7: "no_duplicate_content",
    8: "source_page_preserved",
    9: "extraction_confidence_acceptable",
    10: "documents_correspond_to_same_test",  # paper-level, see validate_extraction
}

MIN_ACCEPTABLE_CONFIDENCE = 0.7


@dataclass(frozen=True)
class ValidationOutcome:
    question_number: int
    validation_status: str  # "validated" | "needs_review"
    checks_failed: list[int] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    fingerprint: str | None = None
    is_duplicate: bool = False
    duplicate_of: int | str | None = None  # another question_number in-batch, or an existing bank id
    # Carried straight through from mapping. "corrupted"/"empty" forces
    # needs_review (so nothing ships an un-recovered explanation silently
    # and the 4b-ii vision-recovery queue has something to read), but is
    # deliberately NOT a numbered check failure — fix (a): explanation
    # quality must not depress the question's score or its
    # extraction-confidence check.
    explanation_quality: str = "clean"


@dataclass(frozen=True)
class ValidationSummary:
    outcomes: list[ValidationOutcome]
    paper_level_errors: list[str]  # checks 6/10 — apply to the whole test paper, not one question
    total_questions: int
    validated_count: int
    needs_review_count: int
    duplicate_count: int


def _validate_one(
    q: MappedQuestion,
    seen_fingerprints: dict[str, int],
    existing_fingerprints: frozenset[str],
) -> ValidationOutcome:
    failed: list[int] = []
    reasons: list[str] = []

    # Check 1: question has a number (always true by construction — see
    # mapping.py's 1..expected_max iteration) and no ambiguous-anchor flag
    # was carried up from extraction.
    ambiguous = any("multiple candidate anchors" in r for r in q.review_reasons)
    if ambiguous:
        failed.append(1)
        reasons.append("question number was ambiguous during extraction (see extraction review reasons)")

    # Check 2: four options present.
    if len(q.options) != 4:
        failed.append(2)
        reasons.append(f"expected 4 options, found {len(q.options)}")

    # Check 3: an answer exists and maps to this question, in range 1-4
    # (answer_key_parser already enforces the 1-4 range structurally — this
    # check is really "did an answer reach this question at all, and is it
    # actually markable on the extracted options").
    has_correct = any(o.is_correct for o in q.options)
    answer_missing = any("no answer-key entry" in r for r in q.review_reasons)
    # The mapping stage independently detects when the answer key's
    # correct_option disagrees with the solution's own restated option
    # (mapping.py) — a real internal-consistency problem with no other
    # check number to attach to. Zero instances on the real fixture (all
    # 180 agree), but folded into check 3 rather than left as a reason
    # mapping.py can produce that no numbered check ever catches.
    answer_solution_disagree = any("disagree" in r for r in q.review_reasons)
    if answer_missing:
        failed.append(3)
        reasons.append("no answer-key entry for this question")
    elif len(q.options) == 4 and not has_correct:
        failed.append(3)
        reasons.append("answer key's correct option does not match any extracted option")
    elif answer_solution_disagree:
        failed.append(3)
        reasons.append("answer key and solution's own restated option disagree")

    # Check 4: a solution exists and maps to this question (orphan solutions
    # can't structurally occur here — solution_parser only emits numbers in
    # range, and mapping.py's union already surfaces one missing its question
    # via "no question text extracted"; this check is the mirror: a question
    # with no solution).
    solution_missing = any("no solution/explanation" in r for r in q.review_reasons)
    if solution_missing:
        failed.append(4)
        reasons.append("no solution/explanation for this question")

    # Check 5: standard and subject both assigned.
    if not q.standard or not q.subject:
        failed.append(5)
        reasons.append("standard and/or subject not assigned")

    # Check 7: content-level duplicate, within this batch AND against the
    # caller-supplied existing-bank fingerprints. standard+subject is
    # explicitly not a duplicate signal (plan §6) — fingerprint alone.
    fp = compute_fingerprint(q.stem_text, [o.text for o in q.options]) if q.stem_text else None
    is_duplicate = False
    duplicate_of: int | str | None = None
    if fp:
        if fp in existing_fingerprints:
            is_duplicate = True
            duplicate_of = "existing_bank"
        elif fp in seen_fingerprints:
            is_duplicate = True
            duplicate_of = seen_fingerprints[fp]
        else:
            seen_fingerprints[fp] = q.question_number
    if is_duplicate:
        failed.append(7)
        reasons.append(f"duplicate content, matches {duplicate_of}")

    # Check 8: source page preserved.
    if q.source_page is None:
        failed.append(8)
        reasons.append("no source page reference")

    # Check 9: QUESTION extraction confidence acceptable — the stem/options
    # text-quality signal (PUA glyphs / fragmentation) plus the numeric
    # floor. Scoped to the question on purpose (fix (a)): it once also
    # looked at "[solution]"-prefixed reasons, which meant a question with
    # a clean stem/options but a math-corrupted worked solution failed
    # this check and had its confidence read as unacceptable — even though
    # the thing a student answers was extracted perfectly. Solution
    # quality is now carried on `explanation_quality` instead (below), so
    # this check and the persisted needs_review flag still agree without
    # conflating the two.
    text_quality_flagged = any(r.startswith("[extraction]") for r in q.review_reasons)
    if text_quality_flagged or q.answer_mapping_confidence < MIN_ACCEPTABLE_CONFIDENCE:
        failed.append(9)
        reasons.append(
            f"question extraction confidence {q.answer_mapping_confidence:.2f} below the "
            f"{MIN_ACCEPTABLE_CONFIDENCE} acceptable floor, or the question stem/options "
            "native text quality was flagged"
        )

    # Explanation quality: reported and needs_review-forcing, never a
    # numbered check failure (fix (a)). "empty" also trips check 4 above
    # via its own absence reason; "corrupted" is the case check 4 can't
    # see (a solution that IS present but is PUA-garbled).
    if q.explanation_quality == "corrupted":
        reasons.append("explanation text is present but math/glyph-corrupted at the source — queued for vision recovery (4b-ii)")
    explanation_needs_recovery = q.explanation_quality in ("corrupted", "empty")

    status = "needs_review" if (failed or explanation_needs_recovery) else "validated"
    return ValidationOutcome(
        question_number=q.question_number,
        validation_status=status,
        checks_failed=failed,
        reasons=reasons,
        fingerprint=fp,
        is_duplicate=is_duplicate,
        duplicate_of=duplicate_of,
        explanation_quality=q.explanation_quality,
    )


def validate_extraction(
    mapping_result: MappingResult,
    pairing_result: PairingResult,
    expected_max: int = 180,
    existing_fingerprints: frozenset[str] = frozenset(),
) -> ValidationSummary:
    paper_errors: list[str] = []

    # Check 10: the two source documents must correspond to the same test —
    # a paper-level gate, evaluated once, not per question.
    if pairing_result.outcome is not PairingOutcome.PAIRED:
        paper_errors.append(
            f"documents did not pass pairing (outcome={pairing_result.outcome.value}): "
            f"{'; '.join(pairing_result.reasons)}"
        )

    # Check 6: no unexplained question-number gaps — a question number in
    # 1..expected_max with NONE of question/answer/solution present at all.
    numbers_present = {q.question_number for q in mapping_result.questions if q.stem_text or q.explanation_text or q.options}
    fully_missing = [n for n in range(1, expected_max + 1) if n not in numbers_present]
    if fully_missing:
        paper_errors.append(f"question numbers with no content from any source: {fully_missing}")

    seen_fingerprints: dict[str, int] = {}
    outcomes = [
        _validate_one(q, seen_fingerprints, existing_fingerprints) for q in mapping_result.questions
    ]

    validated_count = sum(1 for o in outcomes if o.validation_status == "validated")
    needs_review_count = len(outcomes) - validated_count
    duplicate_count = sum(1 for o in outcomes if o.is_duplicate)

    return ValidationSummary(
        outcomes=outcomes,
        paper_level_errors=paper_errors,
        total_questions=len(outcomes),
        validated_count=validated_count,
        needs_review_count=needs_review_count,
        duplicate_count=duplicate_count,
    )
