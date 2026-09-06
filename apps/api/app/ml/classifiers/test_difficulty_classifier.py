import pytest

from app.core import config
from app.ml.classifiers.difficulty_classifier import DifficultyClassifier, QuestionFeatures


@pytest.fixture(autouse=True)
def _tmp_model_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("ML_MODEL_DIR", str(tmp_path))
    monkeypatch.setenv("ML_MIN_TRAINING_SAMPLES", "6")
    config.get_settings.cache_clear()
    yield
    config.get_settings.cache_clear()


def _feature(stem_length, formula_count, solution_length):
    return QuestionFeatures(
        stem_length=stem_length, option_count=4, formula_count=formula_count,
        math_symbol_density=0.02, numeric_density=0.05, has_table=False, has_diagram=False,
        chapter="Mechanics", solution_length=solution_length, solution_step_count=2,
    )


def test_fit_refuses_below_min_samples():
    report = DifficultyClassifier().fit([_feature(50, 0, 50)] * 2, ["easy", "hard"])
    assert report.trained is False
    assert "insufficient training data" in report.reason


def test_fit_refuses_with_only_one_difficulty_present():
    features = [_feature(50, 0, 50)] * 8
    report = DifficultyClassifier().fit(features, ["easy"] * 8)
    assert report.trained is False


def test_fit_trains_a_real_model_and_predict_loads_it():
    easy = [_feature(40, 0, 30) for _ in range(6)]
    hard = [_feature(300, 5, 400) for _ in range(6)]
    features = easy + hard
    labels = ["easy"] * 6 + ["hard"] * 6

    report = DifficultyClassifier().fit(features, labels)
    assert report.trained is True
    assert report.n_classes == 2

    fresh = DifficultyClassifier()
    assert fresh.load() is True
    result = fresh.predict(_feature(45, 0, 35))
    assert result.label in ("easy", "hard", "unclassified")
    assert 0.0 <= result.confidence <= 1.0


def test_predict_before_load_returns_unclassified():
    result = DifficultyClassifier().predict(_feature(50, 0, 50))
    assert result.label == "unclassified"
    assert result.confidence == 0.0


def test_question_features_to_dict_has_expected_keys():
    d = _feature(10, 1, 20).to_dict()
    assert set(d.keys()) == {
        "stem_length", "option_count", "formula_count", "math_symbol_density",
        "numeric_density", "has_table", "has_diagram", "chapter",
        "solution_length", "solution_step_count",
    }
