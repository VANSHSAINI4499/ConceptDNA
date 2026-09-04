from app.ai_pipeline.chapter_normalizer import normalize_chapter


def test_punctuation_variants_collapse_to_one_canonical():
    a, m1 = normalize_chapter("Cell - The Unit of Life", "Botany")
    b, m2 = normalize_chapter("Cell: The Unit of Life", "Botany")
    c, m3 = normalize_chapter("cell the unit of life", "Botany")
    assert m1 and m2 and m3
    assert a == b == c == "Cell: The Unit of Life"


def test_british_american_spelling_folds():
    a, m1 = normalize_chapter("Structural Organization in Animals", "Zoology")
    b, m2 = normalize_chapter("Structural Organisation in Animals", "Zoology")
    assert m1 and m2 and a == b == "Structural Organisation in Animals"


def test_exact_canonical_passes_through():
    assert normalize_chapter("Structure of Atom", "Chemistry") == ("Structure of Atom", True)


def test_close_but_not_exact_still_matches():
    got, matched = normalize_chapter("Units & Measurements", "Physics")
    assert matched and got == "Units and Measurements"


def test_wrong_subject_bucket_still_canonicalises():
    # model put a Physics chapter under a Chemistry call — still canonical
    got, matched = normalize_chapter("units and measurement", "Chemistry")
    assert matched and got == "Units and Measurements"


def test_unknown_chapter_is_cleaned_not_raw_and_flagged():
    got, matched = normalize_chapter("  Some Brand New Chapter - Part 2 ", "Physics")
    assert matched is False
    # cleaned (whitespace + punctuation tidied), never the raw string, and flagged
    assert got == "Some Brand New Chapter: Part 2"
    assert "  " not in got and not got.endswith("-") and got == got.strip()


def test_empty_input():
    assert normalize_chapter("", "Physics") == ("", False)
