from app.ai_pipeline.local_extraction.text_normalizer import normalize_text, split_option_label


def test_normalize_text_fixes_curly_quotes_and_dashes():
    assert normalize_text("it’s a 5–10 m range") == "it's a 5-10 m range"


def test_normalize_text_collapses_soft_linebreaks_but_keeps_paragraphs():
    raw = "This is a\nsingle wrapped\nline.\n\nA new paragraph."
    assert normalize_text(raw) == "This is a single wrapped line.\n\nA new paragraph."


def test_normalize_text_handles_empty_string():
    assert normalize_text("") == ""


def test_split_option_label_parenthesized_number():
    label, value = split_option_label("(2) 3.50 cm")
    assert label == "2"
    assert value == "3.50 cm"


def test_split_option_label_lettered_with_period():
    label, value = split_option_label("A. Increases linearly")
    assert label == "A"
    assert value == "Increases linearly"


def test_split_option_label_no_marker_returns_none():
    label, value = split_option_label("Just some text with no label")
    assert label is None
    assert value == "Just some text with no label"
