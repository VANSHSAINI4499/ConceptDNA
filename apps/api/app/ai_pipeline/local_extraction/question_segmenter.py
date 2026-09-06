"""LOCAL_EXTRACTION_PIPELINE.md Phase 6 — question segmentation + options.

Deliberately reuses `app/ai_pipeline/pdf_ingest/question_parser.py`'s
existing, already-correct, already-battle-tested deterministic anchor
detection and option-splitting (monotonic-numbering validation, false-
positive rejection for bare decimal literals, the "last question absorbs
the page footer" fix, etc. — see that module's own docstrings) instead of
reimplementing question-start/option-marker regexes from scratch. Phase 1's
inventory (docs/EXTRACTION_INVENTORY.md) called this out explicitly: this
pipeline's real job is producing a usable page-text stream from OCR/layout
Blocks for pages the existing text-layer parser can't read — not re-solving
segmentation logic that already works.

The bridge: reconstruct one text-layer-shaped string per page (one line per
Block, in `layout_processor`-assigned reading order) from this pipeline's
own `Block` stream, then hand that to the exact same `parse_questions`
`pdf_ingest` already uses for `embedded_text` pages — so an `embedded_text`
page and a `scanned` page produce a `ParsedQuestion` from the identical
downstream logic, just fed by a different upstream text source.
"""

from __future__ import annotations

from app.ai_pipeline.local_extraction.ir import (
    Document,
    ExtractionError,
    ExtractionErrorType,
    Option,
    ParsedQuestion,
)
from app.ai_pipeline.pdf_ingest.question_parser import parse_questions as _text_parse_questions

EXPECTED_OPTION_COUNT = 4


def _page_text_from_blocks(page) -> str:
    """One line per text-bearing block, in reading order — matches the
    line-oriented assumptions `question_parser`'s regexes (`^...$`,
    MULTILINE) make about a text-layer extraction."""
    text_blocks = [b for b in page.blocks if hasattr(b, "text") and b.type in ("text", "title", "option")]
    text_blocks.sort(key=lambda b: b.reading_order)
    return "\n".join(b.text for b in text_blocks if b.text)


def segment_questions(document: Document, expected_max: int = 180) -> tuple[list[ParsedQuestion], list[ExtractionError]]:
    """Returns every question `question_parser` could confidently anchor,
    plus one ExtractionError per genuine problem (never a silent drop —
    Rules.md/§0 rule 4: no silent assignment, no silent number shifting)."""
    pages_text = [(page.page_number, _page_text_from_blocks(page)) for page in document.pages]

    raw_questions = _text_parse_questions(pages_text, expected_max=expected_max)

    errors: list[ExtractionError] = []
    questions: list[ParsedQuestion] = []
    seen_numbers: set[int] = set()

    for raw in raw_questions:
        if raw.question_number in seen_numbers:
            errors.append(
                ExtractionError(
                    error_type=ExtractionErrorType.DUPLICATE_QUESTION_NUMBER,
                    message=f"Question {raw.question_number} anchored more than once.",
                    page=raw.source_page,
                    question_number=raw.question_number,
                )
            )
            continue
        seen_numbers.add(raw.question_number)

        q_errors: list[ExtractionError] = []
        if not raw.stem_text.strip():
            q_errors.append(
                ExtractionError(
                    error_type=ExtractionErrorType.MISSING_STEM,
                    message=f"Question {raw.question_number}: no stem text.",
                    page=raw.source_page, question_number=raw.question_number,
                )
            )
        if not raw.options:
            q_errors.append(
                ExtractionError(
                    error_type=ExtractionErrorType.MISSING_OPTIONS,
                    message=f"Question {raw.question_number}: no options found.",
                    page=raw.source_page, question_number=raw.question_number,
                )
            )
        elif len(raw.options) != EXPECTED_OPTION_COUNT:
            q_errors.append(
                ExtractionError(
                    error_type=ExtractionErrorType.INVALID_OPTION_COUNT,
                    message=(
                        f"Question {raw.question_number}: found {len(raw.options)} of "
                        f"{EXPECTED_OPTION_COUNT} expected options."
                    ),
                    page=raw.source_page, question_number=raw.question_number, severity="warning",
                )
            )
        order_indices = [o.order_index for o in raw.options]
        if len(order_indices) != len(set(order_indices)):
            q_errors.append(
                ExtractionError(
                    error_type=ExtractionErrorType.DUPLICATE_OPTIONS,
                    message=f"Question {raw.question_number}: duplicate option labels {order_indices}.",
                    page=raw.source_page, question_number=raw.question_number,
                )
            )

        options = [
            Option(label=str(o.order_index), text=o.text, order=o.order_index) for o in raw.options
        ]
        questions.append(
            ParsedQuestion(
                question_number=raw.question_number,
                stem=raw.stem_text,
                options=options,
                source_pages=[raw.source_page],
                errors=q_errors,
            )
        )
        errors.extend(q_errors)

    found_numbers = {q.question_number for q in questions}
    for n in range(1, expected_max + 1):
        if n not in found_numbers:
            errors.append(
                ExtractionError(
                    error_type=ExtractionErrorType.MISSING_QUESTION_NUMBER,
                    message=f"Question {n} was never anchored anywhere in the document.",
                    question_number=n,
                )
            )

    questions.sort(key=lambda q: q.question_number)
    return questions, errors
