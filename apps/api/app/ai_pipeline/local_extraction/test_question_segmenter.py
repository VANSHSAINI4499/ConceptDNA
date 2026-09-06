"""Coverage for question_segmenter.py's bridge into the real, existing
`question_parser.parse_questions` — built from real TextBlock streams (not
mocking the underlying parser, since that parser's own correctness is
already covered by app/ai_pipeline/pdf_ingest's own test suite; this checks
the bridge and this module's own error-detection on top of it)."""

from app.ai_pipeline.local_extraction.ir import Document, ExtractionErrorType, Page, TextBlock
from app.ai_pipeline.local_extraction.question_segmenter import segment_questions


def _block(id_, page, order, text, block_type="text") -> TextBlock:
    return TextBlock(id=id_, page=page, bbox=(0, 0, 10, 10), type=block_type, reading_order=order, confidence=0.95, text=text)


def _clean_two_question_document() -> Document:
    lines_p1 = [
        "1. What is the SI unit of force?",
        "(1)Newton", "(2)Joule", "(3)Watt", "(4)Pascal",
        "2. What is the SI unit of energy?",
        "(1)Newton", "(2)Joule", "(3)Watt", "(4)Pascal",
    ]
    blocks = [_block(f"b{i}", 1, i, line) for i, line in enumerate(lines_p1)]
    page = Page(page_number=1, width=595, height=842, source="scanned", blocks=blocks)
    return Document(job_id="job-1", file_ref="ref", page_count=1, pages=[page])


def test_segment_questions_finds_both_real_questions_cleanly():
    doc = _clean_two_question_document()

    questions, errors = segment_questions(doc, expected_max=2)

    assert [q.question_number for q in questions] == [1, 2]
    assert questions[0].stem == "What is the SI unit of force?"
    assert [o.text for o in questions[0].options] == ["Newton", "Joule", "Watt", "Pascal"]
    assert errors == []


def test_segment_questions_reports_missing_question_number():
    doc = _clean_two_question_document()

    questions, errors = segment_questions(doc, expected_max=3)

    assert [q.question_number for q in questions] == [1, 2]
    missing = [e for e in errors if e.error_type == ExtractionErrorType.MISSING_QUESTION_NUMBER]
    assert len(missing) == 1
    assert missing[0].question_number == 3


def test_segment_questions_reports_invalid_option_count():
    lines = ["1. A question with only two options?", "(1)Yes", "(2)No"]
    blocks = [_block(f"b{i}", 1, i, line) for i, line in enumerate(lines)]
    page = Page(page_number=1, width=595, height=842, source="scanned", blocks=blocks)
    doc = Document(job_id="job-2", file_ref="ref", page_count=1, pages=[page])

    questions, errors = segment_questions(doc, expected_max=1)

    assert len(questions) == 1
    assert any(e.error_type == ExtractionErrorType.INVALID_OPTION_COUNT for e in errors)


def test_segment_questions_ignores_non_text_blocks_when_building_page_text():
    from app.ai_pipeline.local_extraction.ir import FormulaBlock

    formula = FormulaBlock(id="f1", page=1, bbox=(0, 0, 5, 5), reading_order=0, confidence=0.9, latex=r"E=mc^2")
    lines_p1 = [
        "1. What is the SI unit of force?",
        "(1)Newton", "(2)Joule", "(3)Watt", "(4)Pascal",
    ]
    text_blocks = [_block(f"b{i+1}", 1, i + 1, line) for i, line in enumerate(lines_p1)]
    page = Page(page_number=1, width=595, height=842, source="scanned", blocks=[formula, *text_blocks])
    doc = Document(job_id="job-3", file_ref="ref", page_count=1, pages=[page])

    questions, errors = segment_questions(doc, expected_max=1)

    assert len(questions) == 1
    assert questions[0].question_number == 1


def test_segment_questions_assigns_a_formula_to_the_question_it_follows():
    from app.ai_pipeline.local_extraction.ir import FormulaBlock

    lines_p1 = [
        "1. What is the value of x in the equation below?",
        "(1)Newton", "(2)Joule", "(3)Watt", "(4)Pascal",
        "2. What is the SI unit of energy?",
        "(1)Newton", "(2)Joule", "(3)Watt", "(4)Pascal",
    ]
    text_blocks = [_block(f"b{i}", 1, i, line) for i, line in enumerate(lines_p1)]
    # A formula between question 1's option block (order 3) and question 2's
    # anchor (order 4) — must be assigned to question 1, not 2.
    formula = FormulaBlock(id="f1", page=1, bbox=(0, 0, 5, 5), reading_order=4, confidence=0.9, latex=r"x=\frac{1}{2}")
    # Bump question 2's text blocks up in reading_order to leave room for the formula.
    for b in text_blocks[4:]:
        b.reading_order += 1
    page = Page(page_number=1, width=595, height=842, source="scanned", blocks=[*text_blocks, formula])
    doc = Document(job_id="job-4", file_ref="ref", page_count=1, pages=[page])

    questions, errors = segment_questions(doc, expected_max=2)

    q1 = next(q for q in questions if q.question_number == 1)
    q2 = next(q for q in questions if q.question_number == 2)
    assert len(q1.formulas) == 1
    assert q1.formulas[0].latex == r"x=\frac{1}{2}"
    assert q2.formulas == []


def test_segment_questions_leaves_media_unassigned_when_before_any_question():
    from app.ai_pipeline.local_extraction.ir import FormulaBlock

    formula = FormulaBlock(id="f1", page=1, bbox=(0, 0, 5, 5), reading_order=0, confidence=0.9, latex=r"E=mc^2")
    lines_p1 = ["1. What is the SI unit of force?", "(1)Newton", "(2)Joule", "(3)Watt", "(4)Pascal"]
    text_blocks = [_block(f"b{i+1}", 1, i + 1, line) for i, line in enumerate(lines_p1)]
    page = Page(page_number=1, width=595, height=842, source="scanned", blocks=[formula, *text_blocks])
    doc = Document(job_id="job-5", file_ref="ref", page_count=1, pages=[page])

    questions, errors = segment_questions(doc, expected_max=1)

    assert questions[0].formulas == []


def test_segment_questions_assigns_a_diagram_and_table_to_the_question_they_follow():
    from app.ai_pipeline.local_extraction.ir import ImageBlock, TableBlock

    lines_p1 = [
        "1. Refer to the diagram below and the table of values.",
        "(1)Newton", "(2)Joule", "(3)Watt", "(4)Pascal",
        "2. A separate, unrelated question.",
        "(1)Newton", "(2)Joule", "(3)Watt", "(4)Pascal",
    ]
    text_blocks = [_block(f"b{i}", 1, i, line) for i, line in enumerate(lines_p1)]
    for b in text_blocks[4:]:
        b.reading_order += 2
    diagram = ImageBlock(id="i1", page=1, bbox=(0, 0, 5, 5), reading_order=4, confidence=1.0, asset_ref="ref/i1.png")
    table = TableBlock(
        id="t1", page=1, bbox=(0, 0, 5, 5), reading_order=5, confidence=0.8,
        rows=[["1"]], html="<table><tr><td>1</td></tr></table>", n_rows=1, n_cols=1,
    )
    page = Page(page_number=1, width=595, height=842, source="scanned", blocks=[*text_blocks, diagram, table])
    doc = Document(job_id="job-7", file_ref="ref", page_count=1, pages=[page])

    questions, errors = segment_questions(doc, expected_max=2)

    q1 = next(q for q in questions if q.question_number == 1)
    q2 = next(q for q in questions if q.question_number == 2)
    assert len(q1.images) == 1 and q1.images[0].asset_ref == "ref/i1.png"
    assert len(q1.tables) == 1
    assert q2.images == [] and q2.tables == []


def test_segment_questions_handles_a_stem_spanning_multiple_lines():
    lines = [
        "1. A block of mass 2 kg is placed on a frictionless incline.",
        "The incline makes an angle of 30 degrees with the horizontal.",
        "What is the acceleration of the block down the incline?",
        "(1)Newton", "(2)Joule", "(3)Watt", "(4)Pascal",
    ]
    blocks = [_block(f"b{i}", 1, i, line) for i, line in enumerate(lines)]
    page = Page(page_number=1, width=595, height=842, source="scanned", blocks=blocks)
    doc = Document(job_id="job-8", file_ref="ref", page_count=1, pages=[page])

    questions, errors = segment_questions(doc, expected_max=1)

    assert len(questions) == 1
    assert "frictionless incline" in questions[0].stem
    assert "acceleration of the block" in questions[0].stem
    assert len(questions[0].options) == 4


def test_segment_questions_defends_against_a_duplicate_number_from_the_underlying_parser(monkeypatch):
    """Real finding, not assumed: `question_parser.parse_questions` already
    de-duplicates candidates internally (`best_by_number` keeps only the
    highest-scoring one per number — see that module's own Pass 2 comment),
    so this branch is unreachable through the real parser today. Kept as a
    defensive check should that invariant ever change; tested here by
    mocking the parser to return what it currently never would."""
    import app.ai_pipeline.local_extraction.question_segmenter as question_segmenter
    from types import SimpleNamespace

    fake_raw = [
        SimpleNamespace(question_number=1, stem_text="First copy", options=[], source_page=1),
        SimpleNamespace(question_number=1, stem_text="Duplicate copy", options=[], source_page=1),
    ]
    monkeypatch.setattr(question_segmenter, "_text_parse_questions", lambda pages_text, expected_max: fake_raw)

    doc = Document(job_id="job-6", file_ref="ref", page_count=1, pages=[
        Page(page_number=1, width=595, height=842, source="scanned", blocks=[]),
    ])

    questions, errors = segment_questions(doc, expected_max=1)

    assert len(questions) == 1
    assert questions[0].stem == "First copy"
    assert any(e.error_type == ExtractionErrorType.DUPLICATE_QUESTION_NUMBER for e in errors)
