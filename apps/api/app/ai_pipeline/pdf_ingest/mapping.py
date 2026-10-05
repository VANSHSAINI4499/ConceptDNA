"""Mapping (plan §7 Phase 5): deterministic join on question_number of the
three independently-parsed pieces (question, answer, explanation) into one
canonical record per question, plus subject and standard assignment.

Deliberately NOT the validation gate (Phase 6) — a joined record can and
does carry needs_review=True and still comes out of this module; nothing
here decides what blocks persistence. This module's job is only: merge
correctly, and never silently drop or silently guess when a join can't be
made cleanly.
"""

from dataclasses import dataclass, field

from app.ai_pipeline.pdf_ingest.answer_key_parser import AnswerKeyParseResult
from app.ai_pipeline.pdf_ingest.pipeline import ExtractionResult
from app.ai_pipeline.pdf_ingest.solution_parser import ParsedSolution
from app.ai_pipeline.pdf_ingest.standard_normalizer import CANONICAL_STANDARDS, normalize_standard
from app.ai_pipeline.pdf_ingest.subject_assignment import assign_subjects


@dataclass(frozen=True)
class MappedOption:
    order_index: int
    text: str
    is_correct: bool


@dataclass(frozen=True)
class MappedQuestion:
    question_number: int
    standard: str | None
    subject: str | None
    subject_source: str
    stem_text: str
    options: list[MappedOption]
    explanation_text: str | None
    source_page: int | None
    answer_mapping_confidence: float  # 0-1 — QUESTION quality only (stem/options/answer), never explanation
    needs_review: bool
    review_reasons: list[str] = field(default_factory=list)
    # "clean" | "corrupted" | "empty" — the explanation's own state,
    # tracked separately from the question's confidence so a math-corrupted
    # or missing worked solution never depresses the score of an otherwise
    # perfectly-extracted MCQ. Drives needs_review and the 4b-ii vision
    # recovery queue; never a numbered validation-check failure.
    explanation_quality: str = "clean"
    content_source: str = "text_layer"


@dataclass(frozen=True)
class MappingResult:
    standard_used: str | None
    standard_mismatch: bool
    standard_mismatch_reason: str | None
    questions: list[MappedQuestion]


def map_extraction(
    extraction: ExtractionResult,
    *,
    admin_selected_standard: str,
    subject_fixed_range_fallback: dict[str, tuple[int, int]] | None = None,
    expected_max: int = 180,
) -> MappingResult:
    # Standard: admin selection is the primary source (plan §7 Phase 5) —
    # validated against the three canonical values, never silently accepted
    # if it isn't one of them.
    standard_used = admin_selected_standard if admin_selected_standard in CANONICAL_STANDARDS else None
    doc_standard_hint = normalize_standard(extraction.metadata.standard_hint)
    standard_mismatch = bool(
        standard_used and doc_standard_hint and standard_used != doc_standard_hint
    )
    standard_mismatch_reason = (
        f"admin selected '{standard_used}' but the document's own text says '{extraction.metadata.standard_hint}' "
        f"(normalizes to '{doc_standard_hint}')"
        if standard_mismatch
        else None
    )

    subject_assignments = {
        a.question_number: a
        for a in assign_subjects(extraction.answer_key.answers, expected_max, subject_fixed_range_fallback)
    }
    questions_by_number = {q.question_number: q for q in extraction.questions}
    answers_by_number = {a.question_number: a for a in extraction.answer_key.answers}
    solutions_by_number = {s.question_number: s for s in extraction.solutions}

    all_numbers = sorted(
        set(questions_by_number) | set(answers_by_number) | set(solutions_by_number) | set(range(1, expected_max + 1))
    )

    mapped: list[MappedQuestion] = []
    for n in all_numbers:
        reasons: list[str] = []
        q = questions_by_number.get(n)
        a = answers_by_number.get(n)
        s = solutions_by_number.get(n)
        subj = subject_assignments.get(n)

        if q is None:
            reasons.append("no question text extracted for this number")
        if a is None:
            reasons.append("no answer-key entry for this number")
        if s is None:
            reasons.append("no solution/explanation for this number")

        options: list[MappedOption] = []
        if q is not None:
            correct_idx = a.correct_option if a else None
            options = [
                MappedOption(o.order_index, o.text, is_correct=(o.order_index == correct_idx))
                for o in q.options
            ]
            if a is not None and correct_idx not in [o.order_index for o in q.options]:
                reasons.append(
                    f"answer key says option {correct_idx} is correct, but only "
                    f"{[o.order_index for o in q.options]} were extracted"
                )
            if q.needs_review:
                reasons.extend(f"[extraction] {r}" for r in q.review_reasons)

        if a is not None and s is not None and a.correct_option != s.restated_option:
            reasons.append(
                f"answer key ({a.correct_option}) and solution's own restated option "
                f"({s.restated_option}) disagree"
            )
        if s is not None and s.needs_review:
            reasons.extend(f"[solution] {r}" for r in s.review_reasons)

        if subj is None or subj.subject is None:
            reasons.append("subject could not be assigned")
        elif subj.needs_review:
            reasons.append(f"subject assigned via {subj.source}, not a detected header")

        if standard_used is None:
            reasons.append("no valid standard selected at upload")

        # fix (a): the question's confidence reflects QUESTION quality only
        # — stem, options, answer mapping. Explanation problems (a
        # math-corrupted or missing worked solution) are tracked in
        # `explanation_quality` and still force needs_review, but they must
        # never pull down the score of an otherwise clean MCQ. So both the
        # base (present-count) and the penalty (per-reason) exclude
        # everything explanation-scoped: the "[solution] ..." text-quality
        # reasons and the "no solution/explanation ..." absence reason.
        EXPLANATION_SCOPED_REASONS = {"no solution/explanation for this number"}
        question_reasons = [
            r
            for r in reasons
            if not r.startswith("[solution]") and r not in EXPLANATION_SCOPED_REASONS
        ]
        question_present = sum(x is not None for x in (q, a))
        base_confidence = question_present / 2.0
        penalty = 0.15 * len(question_reasons)
        confidence = max(0.0, min(1.0, base_confidence - penalty))

        if s is None or not (s.explanation_text or "").strip():
            explanation_quality = "empty"
        elif s.text_quality is not None and not s.text_quality.trusted:
            explanation_quality = "corrupted"
        else:
            explanation_quality = "clean"

        mapped.append(
            MappedQuestion(
                question_number=n,
                standard=standard_used,
                subject=subj.subject if subj else None,
                subject_source=subj.source if subj else "unresolved",
                stem_text=q.stem_text if q else "",
                options=options,
                explanation_text=s.explanation_text if s else None,
                source_page=q.source_page if q else None,
                answer_mapping_confidence=confidence,
                needs_review=bool(reasons) or explanation_quality != "clean",
                review_reasons=reasons,
                explanation_quality=explanation_quality,
                content_source=q.content_source if q else "text_layer",
            )
        )

    return MappingResult(
        standard_used=standard_used,
        standard_mismatch=standard_mismatch,
        standard_mismatch_reason=standard_mismatch_reason,
        questions=mapped,
    )
