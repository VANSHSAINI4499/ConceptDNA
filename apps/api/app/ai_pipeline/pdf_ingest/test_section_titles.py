from app.ai_pipeline.pdf_ingest.question_parser import parse_questions
from app.ai_pipeline.pdf_ingest.section_titles import cover_topics, strip_section_titles

COVER = """Topics Covered
Physics:
Electromagnetic Induction and Alternating Current
Chemistry:
Structure of Atom
Botany:
Principle of Inheritance and Variation
Zoology:
Structural Organization in Animal- Tissue only (Part Test)
GENERAL INSTRUCTIONS:
1.
Immediately fill in the particulars on this page of the test booklet.
"""


def _strip(page_text, cover=COVER):
    pages = [(1, cover), (5, page_text)]
    cleaned, stripped = strip_section_titles(pages, cover_topics(cover))
    return cleaned[1][1], [s.text for s in stripped]


def test_cover_topics_are_the_lines_under_subject_labels():
    assert cover_topics(COVER) == [
        "Electromagnetic Induction and Alternating Current",
        "Structure of Atom",
        "Principle of Inheritance and Variation",
        "Structural Organization in Animal- Tissue only (Part Test)",
    ]


def test_cover_without_topics_block_gives_nothing():
    assert cover_topics("Some other cover\n1.\nInstructions") == []


def test_exact_title_before_first_question_is_removed():
    text, stripped = _strip("Structure of Atom\n46.\nGiven below are two statements:\n(1) a\n(2) b\n(3) c\n(4) d")
    assert stripped == ["Structure of Atom"]
    assert text.startswith("46.")


def test_title_variants_seen_on_real_papers_are_matched():
    for header in [
        "Electromagnetic Induction, Alternating Current",  # "and" vs ","
        "Principles of Inheritance and Variation",  # plural
        "Structural Organisation in Animals – Tissue only (Part)",  # British spelling
        "Atomic Structure",  # adjective form of "Structure of Atom"
        "Cell Cycle and Cell Division",  # not on this cover, but a canonical chapter
    ]:
        _, stripped = _strip(f"{header}\n46.\nQuestion text\n(1) a")
        assert stripped == [header], header


def test_long_wrapped_header_with_subtopics_is_removed_in_full():
    cover = COVER.replace(
        "Principle of Inheritance and Variation",
        "Fundamentals of Botany (9th & 10th Class Based Concepts), Cell - The Unit of Life (Part Test)",
    )
    page = (
        "Fundamentals of Botany (9th & 10th Class Based Concepts), Cell - The Unit of Life (Part Test)-, "
        "What is a Cell? Discovery of The Cell, Microscopy, Cell Theory, Overview of Cell,\n"
        "Types of Cell, Structure Prokaryotic Cell, Prokaryotic Cells, Eukaryotic Cells\n"
        "91.\nWho first saw a live cell?\n(1) a"
    )
    text, stripped = _strip(page, cover)
    assert len(stripped) == 2
    assert text.lstrip().startswith("91.")


def test_continuation_of_previous_question_is_never_removed():
    for leading in [
        "explanation of A.",
        "(4) None of these",
        "Statement II is correct",  # title-shaped, but no known title
        "incorrect.",
    ]:
        text, stripped = _strip(f"{leading}\n47.\nNext question\n(1) a")
        assert stripped == [], leading
        assert text.startswith(leading)


def test_title_after_the_first_question_on_the_page_is_never_removed():
    page = "46.\nWhich chapter is this question from?\nStructure of Atom\n(1) a\n(2) b"
    text, stripped = _strip(page)
    assert stripped == []
    assert "Structure of Atom" in text


def test_cover_page_itself_is_never_modified():
    pages = [(1, COVER)]
    cleaned, stripped = strip_section_titles(pages, cover_topics(COVER))
    assert cleaned == pages and stripped == []


def test_title_no_longer_lands_in_previous_questions_last_option():
    page4 = "45.\nWhich statements are correct?\n(1) I only\n(2) II only\n(3) I, III and IV only\n(4) II, III and IV only\n"
    page5 = "Structure of Atom\n46.\nThe neutron was discovered by\n(1) Bohr\n(2) Chadwick\n(3) Rutherford\n(4) Thomson\n"
    pages = [(1, COVER), (4, page4), (5, page5)]
    before = {q.question_number: q for q in parse_questions(pages)}
    assert "Structure of Atom" in before[45].options[3].text  # the bug, reproduced
    cleaned, _ = strip_section_titles(pages, cover_topics(COVER))
    after = {q.question_number: q for q in parse_questions(cleaned)}
    assert after[45].options[3].text == "II, III and IV only"
    assert after[46].options[1].text == "Chadwick"


def test_question_number_with_leading_space_is_found():
    # Real case: " 91." — previously missed, and the whole question was
    # swallowed into Q90's last option.
    page = (
        "90.\nWhich is a reaction?\n(1) a\n(2) b\n(3) c\n(4) d\n"
        " 91. In angiosperms, the site of sexual reproduction is;\n(1) seed.\n(2) fruit.\n(3) flower.\n(4) embryo.\n"
    )
    questions = {q.question_number: q for q in parse_questions([(2, page)])}
    assert questions[90].options[3].text == "d"
    assert questions[91].stem_text.startswith("In angiosperms")
    assert [o.text for o in questions[91].options] == ["seed.", "fruit.", "flower.", "embryo."]
