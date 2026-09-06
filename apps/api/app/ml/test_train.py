"""Coverage for train.py's _question_to_features — the real logic worth
testing (regex-based formula/symbol/digit counting, explanation extraction
from the extra JSONB blob, division-by-zero guard on an empty stem). The
DB-query wrapper functions (train_subject/train_chapter/train_difficulty)
are thin SQLAlchemy plumbing already exercised for real by
docs/EXTRACTION_BUILD_LOG.md's live training run."""

from types import SimpleNamespace

from app.ml.train import _question_to_features


def _question(stem_text, chapter=None, extra=None, options=None):
    return SimpleNamespace(stem_text=stem_text, chapter=chapter, extra=extra, options=options or [])


def test_question_to_features_counts_formulas_and_symbols():
    q = _question(r"Given $E=mc^2$ and \frac{1}{2}mv^2, find x + y.")
    features = _question_to_features(q)
    assert features.formula_count == 2  # one $...$ match, one \frac command
    assert features.math_symbol_density > 0


def test_question_to_features_extracts_explanation_from_extra_blob():
    q = _question("A question", extra={"answer_key": {"explanation": "Step 1.\nStep 2."}})
    features = _question_to_features(q)
    assert features.solution_length == len("Step 1.\nStep 2.")
    assert features.solution_step_count == 2  # one newline + the "non-empty" bump


def test_question_to_features_handles_missing_extra_gracefully():
    q = _question("A question", extra=None)
    features = _question_to_features(q)
    assert features.solution_length == 0
    assert features.solution_step_count == 0


def test_question_to_features_option_count_from_relationship():
    q = _question("A question", options=[1, 2, 3, 4])
    features = _question_to_features(q)
    assert features.option_count == 4


def test_question_to_features_never_divides_by_zero_on_effectively_empty_stem():
    q = _question("")
    features = _question_to_features(q)
    assert features.math_symbol_density == 0.0
    assert features.numeric_density == 0.0
