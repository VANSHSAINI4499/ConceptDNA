from app.ai_pipeline.topic_normalizer import normalize_topic


def test_wording_variants_collapse_to_one_canonical():
    a, m1 = normalize_topic("Bohr's Model of Atom", "Structure of Atom")
    b, m2 = normalize_topic("Bohr's Atomic Model", "Structure of Atom")
    c, m3 = normalize_topic("Bohr's Model and Energy of Hydrogen Atom", "Structure of Atom")
    assert m1 and m2 and m3
    assert a == b == c == "Bohr's Model for Hydrogen Atom"


def test_exact_canonical_passes_through():
    assert normalize_topic("Epithelial Tissue", "Structural Organisation in Animals") == (
        "Epithelial Tissue", True,
    )


def test_case_and_punctuation_fold():
    got, matched = normalize_topic("photoelectric effect", "Structure of Atom")
    assert matched and got == "Photoelectric Effect"


def test_alias_for_different_core_wording():
    # "nature" vs "behaviour" — not a spelling variant, needs the explicit alias.
    got, matched = normalize_topic("de Broglie's relationship", "Structure of Atom")
    assert matched and got == "Dual Behaviour of Matter"


def test_singular_plural_alias():
    got, matched = normalize_topic("Muscle Tissue", "Structural Organisation in Animals")
    assert matched and got == "Muscular Tissue"


def test_unknown_chapter_bucket_still_finds_topic_globally():
    # right topic, chapter arg missing/wrong — falls back to the global index.
    got, matched = normalize_topic("Bohr's Atomic Model", None)
    assert matched and got == "Bohr's Model for Hydrogen Atom"


def test_two_part_concatenation_resolves_when_only_one_part_matches():
    got, matched = normalize_topic(
        "Overview of Cell / Cell Shape and Size", "Cell: The Unit of Life"
    )
    assert matched and got == "Overview of Cell"


def test_genuinely_ambiguous_concatenation_stays_flagged():
    got, matched = normalize_topic(
        "Discovery of Cell and Cell Theory", "Cell: The Unit of Life"
    )
    assert matched is False


def test_unknown_topic_is_cleaned_not_raw_and_flagged():
    got, matched = normalize_topic("  Some Brand New Topic - Part 2 ", "Structure of Atom")
    assert matched is False
    assert got == "Some Brand New Topic: Part 2"
    assert "  " not in got and not got.endswith("-") and got == got.strip()


def test_empty_input():
    assert normalize_topic("", "Structure of Atom") == ("", False)
