"""Coverage for base.py's insufficient-data gating and the real fit/predict/
save/load roundtrip (small, fast, real sklearn training — not mocked, since
this is the actual logic the spec cares about getting right)."""

import pytest

from app.core import config
from app.ml.classifiers.subject_classifier import SubjectClassifier


@pytest.fixture(autouse=True)
def _tmp_model_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("ML_MODEL_DIR", str(tmp_path))
    config.get_settings.cache_clear()
    yield
    config.get_settings.cache_clear()


@pytest.fixture(autouse=True)
def _low_min_samples(monkeypatch):
    monkeypatch.setenv("ML_MIN_TRAINING_SAMPLES", "6")
    config.get_settings.cache_clear()
    yield


def test_fit_refuses_when_below_min_samples():
    clf = SubjectClassifier()
    report = clf.fit(["a", "b"], ["Physics", "Chemistry"])
    assert report.trained is False
    assert "insufficient training data" in report.reason


def test_fit_refuses_when_only_one_class():
    clf = SubjectClassifier()
    texts = [f"question {i}" for i in range(10)]
    labels = ["Physics"] * 10
    report = clf.fit(texts, labels)
    assert report.trained is False
    assert "distinct label" in report.reason


def test_fit_refuses_when_a_class_has_fewer_than_two_samples():
    clf = SubjectClassifier()
    texts = [f"physics question {i}" for i in range(9)] + ["a lone chemistry question"]
    labels = ["Physics"] * 9 + ["Chemistry"]
    report = clf.fit(texts, labels)
    assert report.trained is False
    assert "fewer than 2 samples" in report.reason


def test_fit_trains_and_predict_loads_the_real_saved_artifact():
    physics = ["block slides down a frictionless incline", "force equals mass times acceleration"] * 4
    chemistry = ["moles of gas at standard temperature and pressure", "acid base titration endpoint"] * 4
    texts = physics + chemistry
    labels = ["Physics"] * len(physics) + ["Chemistry"] * len(chemistry)

    report = SubjectClassifier().fit(texts, labels)
    assert report.trained is True
    assert report.n_samples == 16
    assert report.n_classes == 2
    assert 0.0 <= report.accuracy <= 1.0

    fresh = SubjectClassifier()
    assert fresh.load() is True
    result = fresh.predict("a block on a frictionless incline")
    assert result.label in ("Physics", "Chemistry", "unclassified")
    assert 0.0 <= result.confidence <= 1.0


def test_predict_before_load_returns_unclassified():
    clf = SubjectClassifier()
    result = clf.predict("anything")
    assert result.label == "unclassified"
    assert result.confidence == 0.0


def test_predict_empty_text_returns_unclassified_even_when_loaded():
    physics = ["block slides down a frictionless incline"] * 5
    chemistry = ["moles of gas at standard temperature"] * 5
    clf = SubjectClassifier()
    clf.fit(physics + chemistry, ["Physics"] * 5 + ["Chemistry"] * 5)

    result = clf.predict("   ")
    assert result.label == "unclassified"


def test_load_returns_false_when_no_artifact_exists():
    clf = SubjectClassifier()
    assert clf.load() is False
