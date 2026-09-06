"""Difficulty classifier — Random Forest over structured numeric features
(never raw text — difficulty is a property of a question's shape/complexity,
not its topic vocabulary). Uses DictVectorizer + RandomForestClassifier
rather than BaseClassifier's TF-IDF text pipeline, since the input here is a
feature dict, not a text blob — reuses BaseClassifier's load/save/artifact
machinery via composition instead of forcing text-classifier shape onto a
structured-feature model.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

import joblib

from app.core.config import get_settings
from app.ml.classifiers.base import UNCLASSIFIED, ClassificationResult, TrainingReport


@dataclass(frozen=True)
class QuestionFeatures:
    stem_length: int
    option_count: int
    formula_count: int
    math_symbol_density: float
    numeric_density: float
    has_table: bool
    has_diagram: bool
    chapter: str | None
    solution_length: int
    solution_step_count: int

    def to_dict(self) -> dict:
        return {
            "stem_length": self.stem_length,
            "option_count": self.option_count,
            "formula_count": self.formula_count,
            "math_symbol_density": self.math_symbol_density,
            "numeric_density": self.numeric_density,
            "has_table": int(self.has_table),
            "has_diagram": int(self.has_diagram),
            "chapter": self.chapter or "unknown",
            "solution_length": self.solution_length,
            "solution_step_count": self.solution_step_count,
        }


class DifficultyClassifier:
    target = "difficulty"

    def __init__(self) -> None:
        self._vectorizer = None
        self._model = None
        self._model_version: str | None = None

    def model_path(self) -> Path:
        return Path(get_settings().ml_model_dir) / "difficulty_classifier.joblib"

    def is_loaded(self) -> bool:
        return self._model is not None

    def load(self) -> bool:
        path = self.model_path()
        if not path.exists():
            return False
        artifact = joblib.load(path)
        self._vectorizer = artifact["vectorizer"]
        self._model = artifact["model"]
        self._model_version = artifact["model_version"]
        return True

    def predict(self, features: QuestionFeatures) -> ClassificationResult:
        if not self.is_loaded():
            return ClassificationResult(label=UNCLASSIFIED, confidence=0.0, model_version=None)

        x = self._vectorizer.transform([features.to_dict()])
        proba = self._model.predict_proba(x)[0]
        classes = self._model.classes_
        best_index = proba.argmax()
        label = str(classes[best_index])
        confidence = float(proba[best_index])

        threshold = get_settings().classification_min_confidence
        if confidence < threshold:
            return ClassificationResult(label=UNCLASSIFIED, confidence=confidence, model_version=self._model_version)
        return ClassificationResult(label=label, confidence=confidence, model_version=self._model_version)

    def fit(self, feature_rows: list[QuestionFeatures], labels: list[str]) -> TrainingReport:
        from collections import Counter

        from sklearn.ensemble import RandomForestClassifier
        from sklearn.feature_extraction import DictVectorizer
        from sklearn.metrics import accuracy_score, f1_score
        from sklearn.model_selection import train_test_split

        min_samples = get_settings().ml_min_training_samples
        n_samples = len(feature_rows)
        n_classes = len(set(labels))
        class_counts = Counter(labels)

        if n_samples < min_samples:
            return TrainingReport(
                trained=False, target=self.target, n_samples=n_samples, n_classes=n_classes,
                reason=f"insufficient training data: {n_samples} labeled samples, need >= {min_samples}",
            )
        if n_classes < 2:
            return TrainingReport(
                trained=False, target=self.target, n_samples=n_samples, n_classes=n_classes,
                reason=f"insufficient training data: only {n_classes} distinct label(s) present (all 3 "
                       "difficulty levels — easy/medium/hard — need real examples)",
            )
        if min(class_counts.values()) < 2:
            return TrainingReport(
                trained=False, target=self.target, n_samples=n_samples, n_classes=n_classes,
                reason="insufficient training data: at least one difficulty level has fewer than 2 samples",
            )

        dicts = [f.to_dict() for f in feature_rows]
        vectorizer = DictVectorizer(sparse=False)
        x = vectorizer.fit_transform(dicts)

        x_train, x_test, y_train, y_test = train_test_split(
            x, labels, test_size=0.2, random_state=42, stratify=labels,
        )
        model = RandomForestClassifier(n_estimators=200, class_weight="balanced", random_state=42)
        model.fit(x_train, y_train)
        y_pred = model.predict(x_test)
        accuracy = float(accuracy_score(y_test, y_pred))
        macro_f1 = float(f1_score(y_test, y_pred, average="macro", zero_division=0))

        model.fit(x, labels)  # refit on everything for the shipped artifact
        model_version = f"difficulty-v{int(time.time())}"

        path = self.model_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump({"vectorizer": vectorizer, "model": model, "model_version": model_version}, path)
        self._vectorizer, self._model, self._model_version = vectorizer, model, model_version

        return TrainingReport(
            trained=True, target=self.target, n_samples=n_samples, n_classes=n_classes,
            accuracy=accuracy, macro_f1=macro_f1, model_version=model_version,
        )
