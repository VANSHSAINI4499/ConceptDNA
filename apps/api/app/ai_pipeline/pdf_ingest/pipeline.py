"""Orchestrates the Phase 4 extraction/parse stages (plan §4/§7 Phase 4):

    input ingestion -> file validation -> PDF type identification ->
    text extraction -> question extraction -> answer-key extraction ->
    solution extraction

Deliberately stops here. Mapping (question_number join across the three
parsed pieces), standard/subject assignment, validation gating, duplicate
detection, and persistence are separate phases (5/6/8) — this module hands
back three independently-parsed pieces plus provenance, nothing joined or
written to the database yet.

Vision fallback (the existing app.ai_pipeline.extractor, demoted to this
tier per the Phase 1/2 decision) is wired as a hook — `needs_vision_fallback`
on a ParsedQuestion — but not invoked automatically here: calling it spends
real Gemini quota, which stays an explicit, later decision, not something a
Phase 4 extraction run does on its own.
"""

from dataclasses import dataclass, field

from app.ai_pipeline.pdf_ingest.answer_key_parser import AnswerKeyParseResult, parse_answer_key
from app.ai_pipeline.pdf_ingest.metadata_parser import ParsedMetadata, parse_metadata
from app.ai_pipeline.pdf_ingest.question_parser import ParsedQuestion, parse_questions
from app.ai_pipeline.pdf_ingest.section_titles import StrippedTitle, cover_topics, strip_section_titles
from app.ai_pipeline.pdf_ingest.solution_parser import ParsedSolution, parse_solutions
from app.ai_pipeline.renderer import extract_text_layer, page_count

HINTS_HEADER_RE = "Hints & Solutions"


class PipelineError(Exception):
    """Raised only for structural failures (e.g. the expected 'Hints &
    Solutions' heading is missing entirely) — never for a low-confidence or
    ambiguous individual question/answer/solution, which is reported via
    needs_review on that record instead (plan §5: never silently drop)."""


@dataclass(frozen=True)
class ExtractionResult:
    metadata: ParsedMetadata
    questions: list[ParsedQuestion]
    answer_key: AnswerKeyParseResult
    solutions: list[ParsedSolution]
    question_pdf_page_count: int
    solution_pdf_page_count: int
    section_titles_removed: list[StrippedTitle] = field(default_factory=list)


def _all_pages_text(pdf_bytes: bytes) -> list[tuple[int, str]]:
    n = page_count(pdf_bytes)
    return [(p, extract_text_layer(pdf_bytes, p)) for p in range(1, n + 1)]


def extract(question_pdf_bytes: bytes, solution_pdf_bytes: bytes, expected_max_questions: int = 180) -> ExtractionResult:
    question_pages = _all_pages_text(question_pdf_bytes)
    solution_pages = _all_pages_text(solution_pdf_bytes)

    question_full_text = "".join(t for _, t in question_pages)
    solution_full_text = "".join(t for _, t in solution_pages)

    # Metadata: prefer the question paper's cover page, fall back to the
    # solutions doc's footer — both carry it (confirmed live), so a value
    # missing from one is filled from the other rather than left null when
    # it didn't have to be.
    meta_from_questions = parse_metadata(question_full_text)
    meta_from_solutions = parse_metadata(solution_full_text)
    metadata = ParsedMetadata(
        max_marks=meta_from_questions.max_marks or meta_from_solutions.max_marks,
        test_date_raw=meta_from_questions.test_date_raw or meta_from_solutions.test_date_raw,
        duration_minutes=meta_from_questions.duration_minutes or meta_from_solutions.duration_minutes,
        phase=meta_from_questions.phase or meta_from_solutions.phase,
        test_name=meta_from_questions.test_name or meta_from_solutions.test_name,
        standard_hint=meta_from_questions.standard_hint or meta_from_solutions.standard_hint,
        marking_positive=meta_from_questions.marking_positive or meta_from_solutions.marking_positive,
        marking_negative=meta_from_questions.marking_negative or meta_from_solutions.marking_negative,
        total_questions=meta_from_questions.total_questions or meta_from_solutions.total_questions,
    )

    # Subject-section titles ("Structure of Atom" at the top of the page
    # where Chemistry starts) would otherwise be glued onto the previous
    # question's last option. See section_titles.py.
    question_pages_for_parsing, section_titles_removed = strip_section_titles(
        question_pages, cover_topics(question_pages[0][1]) if question_pages else []
    )
    questions = parse_questions(question_pages_for_parsing, expected_max=expected_max_questions)

    split_pos = solution_full_text.find(HINTS_HEADER_RE)
    if split_pos == -1:
        raise PipelineError(
            f"'{HINTS_HEADER_RE}' heading not found in the solutions PDF — cannot separate the "
            "answer-key block from the explanations block. Structural failure, not a per-question "
            "ambiguity; this whole document needs PAIRING_REVIEW_REQUIRED / needs_review at the "
            "test_paper level (Phase 6)."
        )
    answer_key_block = solution_full_text[:split_pos]
    hints_block = solution_full_text[split_pos + len(HINTS_HEADER_RE):]

    answer_key = parse_answer_key(answer_key_block, expected_max=expected_max_questions)
    solutions = parse_solutions(hints_block, expected_max=expected_max_questions)

    return ExtractionResult(
        metadata=metadata,
        questions=questions,
        answer_key=answer_key,
        solutions=solutions,
        question_pdf_page_count=len(question_pages),
        solution_pdf_page_count=len(solution_pages),
        section_titles_removed=section_titles_removed,
    )
