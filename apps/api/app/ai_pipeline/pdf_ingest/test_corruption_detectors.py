import pytest

from app.ai_pipeline.pdf_ingest.corruption_detectors import classify_equation_corruption, has_pua


def test_has_pua_ignores_ordinary_hyphen():
    # Regression: the PUA character class once lost its invisible range
    # start during an edit, leaving "[-...]", which matched every hyphen.
    assert not has_pua("a - b")
    assert not has_pua("CH3-CH2-OH")


@pytest.mark.parametrize("cp", [0xE000, 0xF073, 0xF8FF, 0xF0000, 0x10FFFD])
def test_has_pua_detects_every_pua_plane(cp):
    assert has_pua(f"d {chr(cp)} bonding")


@pytest.mark.parametrize(
    "text, expected",
    [
        ("( ) 1 2 mg h h +", "empty_parens"),
        ("5 PCl", "leading_subscript_formula"),
        ("1 2 7 0 a a + =", "consecutive_digits"),
        ("1.66 × 1024", "token_salad"),
        ("2 3 CO −", "token_salad"),
        ("3 3 3 CH COCl,H PO", "token_salad"),  # "COCl" is not a real word
        ("Among  2 2 2 CaH ,BeH ,BaH , the order of ionic  character is;", "consecutive_digits"),
        ("Out of  4 XeF ,  4 SF and  4 SiF , which has tetrahedral structure ?", "inline_digit_formula"),
    ],
)
def test_real_corruption_is_flagged(text, expected):
    assert classify_equation_corruption(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "5 N",
        "28 u",
        "TT × Tt",
        "AaBb × aabb",
        "e = 0",
        "a = g",
        "Given : K L M N 2 8 11 2 The number of electrons present in l = 2 is:",
        "Hybridisation of carbon in formic acid is:",
        "None of these",
        "1 - 2 μm.",
        "10 - 20 µm.",
        "R - CH2 - X",
        "C6H5 - CO - C6H5",
        "P - Q",
        "Zn - Hg/Conc. HCl",
        "10 - 15 micrometer.",
        "Tt RR × ttrr.",
    ],
)
def test_legitimate_content_is_not_flagged(text):
    assert classify_equation_corruption(text) is None
