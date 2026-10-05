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


def test_empty_page_is_retried_once_then_succeeds():
    responses = [PageExtraction(questions=[]), PageExtraction(questions=[RECOVERED_READ])]
    calls = []

    def flaky(png, page):
        calls.append(page)
        return responses[len(calls) - 1]

    out, summary = recover_corrupted_questions([CORRUPT], b"pdf", read_page=flaky)
    assert len(calls) == 2
    assert summary.recovered == 1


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
