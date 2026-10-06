from types import SimpleNamespace

import pytest

from app.ai_pipeline.pdf_ingest import vision_recovery
from app.ai_pipeline.pdf_ingest.question_parser import ParsedOption, ParsedQuestion
from app.ai_pipeline.pdf_ingest.vision_recovery import recover_corrupted_questions
from app.ai_pipeline.schemas import ExtractedOption, ExtractedQuestion, PageExtraction


@pytest.fixture(autouse=True)
def _no_real_render(monkeypatch):
    monkeypatch.setattr(vision_recovery, "render_page", lambda pdf, page, dpi: SimpleNamespace(png_bytes=b"png"))


def _pq(n, stem, options, page=3):
    return ParsedQuestion(
        question_number=n,
        stem_text=stem,
        options=[ParsedOption(i + 1, t) for i, t in enumerate(options)],
        source_page=page,
        needs_review=False,
    )


def _eq(n, stem, options, *, option_type="latex", structured_data=None):
    return ExtractedQuestion(
        source_question_number=n,
        question_type="single_correct",
        stem_text=stem,
        options=[
            ExtractedOption(order_index=i, label=f"({i + 1})", option_type=option_type, content=t)
            for i, t in enumerate(options)
        ],
        structured_data=structured_data or {},
        model_confidence=0.9,
    )


def _reader(*questions):
    calls = []

    def read(png, page):
        calls.append(page)
        return PageExtraction(questions=list(questions))

    read.calls = calls
    return read


CORRUPT = _pq(41, "A body falls from h1 and rises to h2. Change in momentum is", [
    "( ) 1 2 mg h h +", "( ) 1 2 2 2 m gh gh +", "( ) 1 2 2 2 m gh gh −", "Zero",
])
CLEAN = _pq(42, "The SI unit of force is", ["newton", "joule", "watt", "pascal"])
RECOVERED_READ_OPTIONS = [
    "mg(h_1 + h_2)", r"m(\sqrt{2gh_1} + \sqrt{2gh_2})", r"m(\sqrt{2gh_1} - \sqrt{2gh_2})", "Zero",
]
RECOVERED_READ = _eq(41, "ignored, stem was clean", RECOVERED_READ_OPTIONS)


def test_clean_paper_makes_no_vision_calls():
    reader = _reader()
    out, summary = recover_corrupted_questions([CLEAN], b"pdf", read_page=reader)
    assert out == [CLEAN]
    assert reader.calls == []
    assert summary.flagged == 0


def test_corrupted_options_are_replaced_and_clean_fields_kept():
    out, summary = recover_corrupted_questions([CORRUPT, CLEAN], b"pdf", read_page=_reader(RECOVERED_READ))
    fixed = out[0]
    assert [o.text for o in fixed.options] == [
        "mg(h_1 + h_2)", r"m(\sqrt{2gh_1} + \sqrt{2gh_2})", r"m(\sqrt{2gh_1} - \sqrt{2gh_2})", "Zero",
    ]
    assert fixed.stem_text == CORRUPT.stem_text  # stem was clean, never overwritten
    assert fixed.content_source == "vision_recovered"
    assert fixed.needs_review is False
    assert out[1] == CLEAN
    assert (summary.flagged, summary.recovered, summary.unrecovered) == (1, 1, 0)


def test_one_read_per_page_even_with_several_corrupted_questions():
    second = _pq(43, "Out of  4 XeF ,  4 SF and  4 SiF , which is tetrahedral?", ["a", "b", "c", "d"])
    reader = _reader(RECOVERED_READ, _eq(43, r"Out of XeF$_4$, SF$_4$ and SiF$_4$, which is tetrahedral?", ["a", "b", "c", "d"]))
    out, summary = recover_corrupted_questions([CORRUPT, second], b"pdf", read_page=reader)
    assert reader.calls == [3]
    assert summary.recovered == 2


def test_no_reader_flags_needs_review_instead_of_passing_through():
    out, summary = recover_corrupted_questions([CORRUPT], b"pdf", read_page=None)
    assert out[0].needs_review is True
    assert any("option 1 looks corrupted" in r for r in out[0].review_reasons)
    assert any("not enabled" in r for r in out[0].review_reasons)
    assert out[0].options == CORRUPT.options
    assert summary.unrecovered == 1


@pytest.mark.parametrize(
    "read, expected_reason",
    [
        (_eq(99, "other question", ["a", "b", "c", "d"]), "did not return question 41"),
        (_eq(41, "x", ["a", "b", "c"]), "found 3 options"),
        (_eq(41, "x", ["a", "b", "c", "d"], structured_data={"list_1": ["p"]}), "structured data"),
        (_eq(41, "x", ["graph", "graph", "graph", "graph"], option_type="image"), "is a graphic"),
        (_eq(41, "x", ["( ) 1 2 still", *RECOVERED_READ_OPTIONS[1:]]), "still corrupted"),
        (_eq(41, "x", [r"\frac{1}{3}mgh", "b", "c", "d"]), "changes its numbers"),
    ],
)
def test_unsafe_reads_are_rejected_and_flagged(read, expected_reason):
    out, _ = recover_corrupted_questions([CORRUPT], b"pdf", read_page=_reader(read))
    assert out[0].needs_review is True
    assert out[0].options == CORRUPT.options
    assert any(expected_reason in r for r in out[0].review_reasons)


def test_empty_page_read_once_and_flagged_not_retried_here():
    # Retrying an empty read is the router's job (generate_model_first with
    # an accept check); a second retry layer here would multiply API calls.
    calls = []

    def empty(png, page):
        calls.append(page)
        return PageExtraction(questions=[])

    out, summary = recover_corrupted_questions([CORRUPT], b"pdf", read_page=empty)
    assert len(calls) == 1
    assert summary.recovered == 0 and summary.unrecovered == 1
    assert out[0].needs_review
    assert any("no questions" in r for r in out[0].review_reasons)


def test_default_page_reader_requires_questions_from_strong_chain(monkeypatch):
    from app.ai_pipeline import extractor
    from app.ai_pipeline.pdf_ingest import vision_recovery
    from app.core.config import get_settings

    seen = {}

    def fake_extract_page(png, page, **kwargs):
        seen.update(kwargs)
        return PageExtraction(questions=[RECOVERED_READ]), "gemini-3.6-flash"

    monkeypatch.setattr(extractor, "extract_page", fake_extract_page)
    vision_recovery.default_page_reader(b"png", 3)
    assert seen["require_questions"] is True
    assert seen["models"] == get_settings().gemini_recovery_models
    assert seen["max_attempts"] == get_settings().vision_recovery_max_attempts
    assert seen["max_keys_per_model"] == get_settings().vision_recovery_keys_per_model
    assert not any("lite" in m for m in seen["models"])


def test_vertically_fragmented_stem_is_detected_and_replaced():
    # Real text-layer output for fixture Q2 (options had PUA brackets too).
    q2 = _pq(2, "The force F is given in terms of time t and\ndisplacement \nx \nby \nthe \nequation\ncos\nsin\n=\n+\nF\nA\nBx\nC\nDt . Then the dimensions of\nD/B are", [
        "0 0\n0\nM L T\n\n", "0 0\n1\nM L T−\n", "0\n1\n0\nM L T\n−\n", "0 1\n1\nM L T−\n",
    ], page=2)
    read = _eq(2, r"The force $F$ is given in terms of time $t$ and displacement $x$ by the equation $F = A \cos Bx + C \sin Dt$. Then the dimensions of $D/B$ are", [
        "[M^0 L^0 T^0]", "[M^0 L^0 T^{-1}]", "[M^0 L^{-1} T^0]", "[M^0 L^1 T^{-1}]",
    ])
    out, summary = recover_corrupted_questions([q2], b"pdf", read_page=_reader(read))
    assert summary.recovered == 1, out[0].review_reasons
    assert r"A \cos Bx" in out[0].stem_text
    assert out[0].options[3].text == "[M^0 L^1 T^{-1}]"


def test_undetected_garbled_option_is_fixed_when_both_readings_agree():
    # Real fixture Q16: only option 2 had a PUA glyph; options 1 and 3 had a
    # displaced superscript no detector catches ("2\n0.007m" is 0.007 m^2).
    q16 = _pq(16, "Which of the following has the highest number of\nsignificant figures?", [
        "2\n0.007m", "24\n2.64 10\nkg\n", "2\n0.0006032m", "6.3200J",
    ], page=2)
    read = _eq(16, "Which of the following has the highest number of significant figures?", [
        r"0.007\text{m}^2", r"2.64 \times 10^{24}\text{kg}", r"0.0006032\text{m}^2", r"6.3200\text{J}",
    ])
    out, summary = recover_corrupted_questions([q16], b"pdf", read_page=_reader(read))
    assert summary.recovered == 1, out[0].review_reasons
    assert [o.text for o in out[0].options] == [o.content for o in read.options]


def test_clean_field_is_never_replaced_by_a_read_with_different_digits():
    q = _pq(7, "If V = 100 V and I = 2 A, then the power is", ["( ) 1 2 mg h h +", "b", "c", "d"])
    misread = _eq(7, "If V = 10 V and I = 2 A, then the power is", [r"\frac{1}{2}mgh", "b", "c", "d"])
    out, _ = recover_corrupted_questions([q], b"pdf", read_page=_reader(misread))
    assert out[0].stem_text == q.stem_text  # 100 -> 10 would change the question
    assert out[0].options[0].text == r"\frac{1}{2}mgh"


def test_clean_field_is_kept_when_vision_says_something_different():
    q = _pq(8, "Which gas is evolved?", ["( ) 1 2 mg h h +", "hydrogen", "oxygen", "nitrogen"])
    read = _eq(8, "Which gas is evolved?", [r"\frac{1}{2}mgh", "carbon dioxide", "oxygen", "nitrogen"])
    out, _ = recover_corrupted_questions([q], b"pdf", read_page=_reader(read))
    assert out[0].options[1].text == "hydrogen"


Q70_TEXT_LAYER = [
    "2\n2\n2\n1\n1\nx\ny\nz\n1s ,2s 2p ,2p ,2p",
    "2\n2\n2\n2\n0\nx\ny\nz\n1s ,2s 2p ,2p ,2p",
    "2\n2\n0\n2\n2\nx\ny\nz\n1s ,2s 2p ,2p ,2p",
    "2\n2\n2\n0\n2\nx\ny\nz\n1s ,2s 2p ,2p ,2p",
]


def _q70():
    return _pq(70, "Which of the following electronic configuration obeys Hund's rule?", Q70_TEXT_LAYER, page=7)


def test_real_vision_misread_that_changes_superscripts_is_rejected():
    # The exact misread seen live: options 1 and 2 had one superscript wrong
    # (page: 1s2,2s2 2px2,2py1,2pz1 / 1s2,2s2 2px2,2py2,2pz0). For a Hund's
    # rule question that changes the correct answer.
    misread = _eq(70, "Which of the following electronic configuration obeys Hund's rule?", [
        "1s^2, 2s^2 2p_x^1, 2p_y^1, 2p_z^1",
        "1s^2, 2s^2 2p_x^2, 2p_y^1, 2p_z^0",
        "1s^2, 2s^2 2p_x^0, 2p_y^2, 2p_z^2",
        "1s^2, 2s^2 2p_x^2, 2p_y^0, 2p_z^2",
    ])
    out, summary = recover_corrupted_questions([_q70()], b"pdf", read_page=_reader(misread))
    assert summary.unrecovered == 1
    assert out[0].needs_review is True
    assert any("option 1 changes its numbers" in r for r in out[0].review_reasons)
    assert [o.text for o in out[0].options] == Q70_TEXT_LAYER


def test_correct_vision_read_of_the_same_question_is_accepted():
    correct = _eq(70, "Which of the following electronic configuration obeys Hund's rule?", [
        "1s^2, 2s^2 2p_x^2, 2p_y^1, 2p_z^1",
        "1s^2, 2s^2 2p_x^2, 2p_y^2, 2p_z^0",
        "1s^2, 2s^2 2p_x^0, 2p_y^2, 2p_z^2",
        "1s^2, 2s^2 2p_x^2, 2p_y^0, 2p_z^2",
    ])
    out, summary = recover_corrupted_questions([_q70()], b"pdf", read_page=_reader(correct))
    assert summary.recovered == 1, out[0].review_reasons
    assert out[0].options[0].text == "1s^2, 2s^2 2p_x^2, 2p_y^1, 2p_z^1"


def test_reader_errors_never_crash_the_upload():
    def broken(png, page):
        raise RuntimeError("quota exhausted")

    out, summary = recover_corrupted_questions([CORRUPT], b"pdf", read_page=broken)
    assert out[0].needs_review is True
    assert any("quota exhausted" in r for r in out[0].review_reasons)
    assert summary.page_failures == {3: "RuntimeError: quota exhausted"}


def test_three_line_stacked_fraction_option_is_replaced():
    # Fixture Q30: option 3 is 1/n^2 cm, text layer "2\n1 cm\nn". With a
    # 4-line floor it went undetected and shipped garbled in a "recovered"
    # question (the similarity rule rightly refused to swap an unflagged field).
    from app.ai_pipeline.pdf_ingest.content_quality import field_corruption

    assert field_corruption("2\n1 cm\nn") == "fragmented_layout"
    assert field_corruption("5\n6\n−") == "fragmented_layout"
    # Not fragmentation: short single/two-line options and ordinary multi-line stems.
    assert field_corruption("5 N") is None
    assert field_corruption("10 m\n20 m") is None
    assert field_corruption("Statement I: A is true.\nStatement II: B is false.\nChoose the correct answer.") is None

    q30 = _pq(30, "The least count of the Vernier scale calipers is:", [
        "1/((n+1)(n-1)) cm", "1/n cm", "2\n1 cm\nn", "1/(n(n+1)) cm",
    ], page=3)
    read = _eq(30, "The least count of the Vernier scale calipers is:", [
        r"\frac{1}{(n+1)(n-1)}\text{ cm}", r"\frac{1}{n}\text{ cm}", r"\frac{1}{n^2}\text{ cm}", r"\frac{1}{n(n+1)}\text{ cm}",
    ])
    out, summary = recover_corrupted_questions([q30], b"pdf", read_page=_reader(read))
    assert summary.recovered == 1, out[0].review_reasons
    assert out[0].options[2].text == r"\frac{1}{n^2}\text{ cm}"


def test_vision_adding_a_minus_sign_is_rejected():
    # Live 0fc2e53b Q69: option 1 "1.66 × 10^24" read as "1.66 × 10^{-24}",
    # identical to option 2. Same digits, so only a sign check catches it.
    q = _pq(69, "The mass of 1 amu is", ["1.66 × 1024", "1.66 × 10-24", "1.66 × 10-27", "9.1 × 10-28"])
    read = _eq(69, "The mass of 1 amu is", [r"1.66 \times 10^{-24}", r"1.66 \times 10^{-24}", r"1.66 \times 10^{-27}", r"9.1 \times 10^{-28}"])
    out, summary = recover_corrupted_questions([q], b"pdf", read_page=_reader(read))
    assert summary.recovered == 0
    assert any("minus sign" in r for r in out[0].review_reasons)
    assert out[0].options[0].text == "1.66 × 1024"


def test_sign_check_allows_a_minus_the_text_layer_already_had():
    q = _pq(13, "Find the acceleration.", ["2\n8 m/s\n−", "1 m/s", "2 m/s", "3 m/s"])
    read = _eq(13, "Find the acceleration.", [r"-8\text{ m/s}^2", "1 m/s", "2 m/s", "3 m/s"])
    out, summary = recover_corrupted_questions([q], b"pdf", read_page=_reader(read))
    assert summary.recovered == 1, out[0].review_reasons
    assert out[0].options[0].text == r"-8\text{ m/s}^2"


def test_vision_markdown_table_is_rejected():
    # Live e8859dee Q178: the student view renders LaTeX, not Markdown.
    q = _pq(178, "Partial pressures are given below.\nGas\nA\nB\nO2\n159\n104", ["a", "b", "c", "d"])
    read = _eq(178, "Partial pressures are given below. | Gas | A | B |\n| :--- | :--- | :--- |\n| O2 | 159 | 104 |", ["a", "b", "c", "d"])
    out, summary = recover_corrupted_questions([q], b"pdf", read_page=_reader(read))
    assert summary.recovered == 0
    assert any("Markdown table" in r for r in out[0].review_reasons)
