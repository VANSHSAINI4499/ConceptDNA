"""LOCAL_EXTRACTION_PIPELINE.md Phase 7 — answer key + deterministic
mapping, plus the answer/solution cross-check the spec explicitly calls
out ("Answer Key: Q1 -> B. Solution: Q1 -> (B). If they disagree:
ANSWER_SOLUTION_CONFLICT").

Reuses `app/ai_pipeline/pdf_ingest`'s existing, already-correct
`parse_answer_key`/`parse_solutions` (deterministic `question_number`-keyed
regex parsing, exact integer match only, no fuzzy/ML mapping) rather than
reimplementing them — same reasoning as question_segmenter.py. This
module's own job is the join across the three parsed pieces (questions,
answer key, solutions) plus the conflict/error detection the spec asks for.
"""

from __future__ import annotations

from app.ai_pipeline.local_extraction.ir import Document, ExtractionError, ExtractionErrorType
from app.ai_pipeline.pdf_ingest.answer_key_parser import parse_answer_key
from app.ai_pipeline.pdf_ingest.solution_parser import parse_solutions

HINTS_HEADER_RE = "Hints & Solutions"


def _page_text_from_blocks(page) -> str:
    text_blocks = [b for b in page.blocks if hasattr(b, "text") and b.type in ("text", "title", "option")]
    text_blocks.sort(key=lambda b: b.reading_order)
    return "\n".join(b.text for b in text_blocks if b.text)


def _full_text(document: Document) -> str:
    return "".join(_page_text_from_blocks(page) + "\n" for page in document.pages)


class SolutionPairingError(Exception):
    """Structural failure — the 'Hints & Solutions' heading is missing
    entirely, so the answer-key block can't be separated from the
    explanations block. Mirrors pdf_ingest.pipeline.PipelineError exactly;
    this whole document needs review, not a per-question flag."""


def map_answers_and_solutions(
    solution_document: Document, expected_max: int = 180,
) -> tuple[dict[int, str], dict[int, str], list[ExtractionError]]:
    """Returns (question_number -> correct_answer_label,
    question_number -> explanation_text, errors). Labels are '1'-'4' (this
    pipeline's own Option.label convention, matching question_segmenter.py)
    — the caller joins these onto ParsedQuestion.options by label, never by
    position."""
    full_text = _full_text(solution_document)
    split_pos = full_text.find(HINTS_HEADER_RE)
    if split_pos == -1:
        raise SolutionPairingError(
            f"'{HINTS_HEADER_RE}' heading not found — cannot separate the answer-key block "
            "from the explanations block."
        )

    answer_key_block = full_text[:split_pos]
    hints_block = full_text[split_pos + len(HINTS_HEADER_RE):]

    answer_key_result = parse_answer_key(answer_key_block, expected_max=expected_max)
    solutions = parse_solutions(hints_block, expected_max=expected_max)

    errors: list[ExtractionError] = []

    for n in answer_key_result.duplicate_numbers:
        errors.append(
            ExtractionError(
                error_type=ExtractionErrorType.DUPLICATE_QUESTION_NUMBER,
                message=f"Answer key has more than one entry for question {n}.",
                question_number=n,
            )
        )
    for n, raw in answer_key_result.invalid_options:
        errors.append(
            ExtractionError(
                error_type=ExtractionErrorType.MISSING_CORRECT_ANSWER,
                message=f"Question {n}: answer key option {raw!r} is not a valid 1-4 option.",
                question_number=n,
            )
        )

    correct_answers: dict[int, str] = {a.question_number: str(a.correct_option) for a in answer_key_result.answers}
    explanations: dict[int, str] = {s.question_number: s.explanation_text for s in solutions}
    restated_options: dict[int, int] = {s.question_number: s.restated_option for s in solutions}

    for n in range(1, expected_max + 1):
        has_key = n in correct_answers
        has_solution = n in explanations
        if not has_key and not has_solution:
            continue  # already reported as MISSING_QUESTION_NUMBER upstream if it's missing everywhere
        if not has_key:
            errors.append(
                ExtractionError(
                    error_type=ExtractionErrorType.ANSWER_MAPPING_FAILED,
                    message=f"Question {n}: has a solution but no answer-key entry.",
                    question_number=n,
                )
            )
        if not has_solution:
            errors.append(
                ExtractionError(
                    error_type=ExtractionErrorType.ANSWER_MAPPING_FAILED,
                    message=f"Question {n}: has an answer-key entry but no solution/explanation.",
                    question_number=n,
                    severity="warning",
                )
            )
        if has_key and n in restated_options and int(correct_answers[n]) != restated_options[n]:
            errors.append(
                ExtractionError(
                    error_type=ExtractionErrorType.ANSWER_SOLUTION_CONFLICT,
                    message=(
                        f"Question {n}: answer key says option {correct_answers[n]}, but the solution "
                        f"restates option {restated_options[n]}."
                    ),
                    question_number=n,
                )
            )

    return correct_answers, explanations, errors
