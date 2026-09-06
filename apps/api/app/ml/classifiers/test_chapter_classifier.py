import pytest

from app.core import config
from app.ml.classifiers.chapter_classifier import ChapterClassifier


@pytest.fixture(autouse=True)
def _tmp_model_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("ML_MODEL_DIR", str(tmp_path))
    monkeypatch.setenv("ML_MIN_TRAINING_SAMPLES", "6")
    config.get_settings.cache_clear()
    yield
    config.get_settings.cache_clear()


def test_target_is_namespaced_by_subject():
    clf = ChapterClassifier("Physics")
    assert clf.target == "chapter_physics"
    assert "chapter_physics" in str(clf.model_path())


def test_two_chapter_classifiers_for_different_subjects_use_different_artifacts():
    physics = ChapterClassifier("Physics")
    chemistry = ChapterClassifier("Chemistry")
    assert physics.model_path() != chemistry.model_path()


def test_fit_trains_a_real_per_subject_model():
    mechanics = ["a block slides down an incline", "newton's second law applied to a pulley"] * 4
    optics = ["a convex lens forms a real image", "refraction through a glass prism"] * 4
    texts = mechanics + optics
    labels = ["Mechanics"] * len(mechanics) + ["Optics"] * len(optics)

    report = ChapterClassifier("Physics").fit(texts, labels)

    assert report.trained is True
    assert report.target == "chapter_physics"

    fresh = ChapterClassifier("Physics")
    assert fresh.load() is True
    result = fresh.predict("a block on an incline with friction")
    assert result.label in ("Mechanics", "Optics", "unclassified")
