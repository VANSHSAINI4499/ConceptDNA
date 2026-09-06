"""Shared base for the local classifiers (LOCAL_EXTRACTION_PIPELINE.md
Phase 8): load an already-trained joblib artifact, predict with a
confidence score, and expose the training entry point every subclass
reuses. The one rule every subclass must honor: **never train on fewer
than `ml_min_training_samples` labeled rows** — return "insufficient
training data" instead, and `predict()` must then return `unclassified`
with `confidence=0.0` rather than a plausible-looking guess.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

import joblib

from app.core.config import get_settings

UNCLASSIFIED = "unclassified"


@dataclass(frozen=True)
class ClassificationResult:
    label: str
    confidence: float
    model_version: str | None


@dataclass(frozen=True)
class TrainingReport:
    trained: bool
    target: str
    n_samples: int
    n_classes: int
    accuracy: float | None = None
    macro_f1: float | None = None
    model_version: str | None = None
    reason: str | None = None  # set when trained=False (e.g. "insufficient training data")


class InsufficientTrainingDataError(Exception):
    """Raised by build_pipeline()/fit() call sites that want to treat this
    as exceptional; the training CLI catches it and reports honestly rather
    than letting it crash the whole `--target all` run."""


class BaseClassifier:
    target: str = "base"

    def __init__(self) -> None:
        self._pipeline = None
        self._model_version: str | None = None

    def model_path(self) -> Path:
        return Path(get_settings().ml_model_dir) / f"{self.target}_classifier.joblib"

    def is_loaded(self) -> bool:
        return self._pipeline is not None

    def load(self) -> bool:
        """Loads a previously-trained artifact if one exists. Returns
        whether a model is now available — callers must check this before
        trusting predict(), since an unloaded classifier always returns
        `unclassified`/confidence 0.0 by design, not by accident."""
        path = self.model_path()
        if not path.exists():
            return False
        artifact = joblib.load(path)
        self._pipeline = artifact["pipeline"]
        self._model_version = artifact["model_version"]
        return True

    def _save(self, pipeline, model_version: str) -> None:
        path = self.model_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump({"pipeline": pipeline, "model_version": model_version, "target": self.target}, path)
        self._pipeline = pipeline
        self._model_version = model_version

    def predict(self, text: str) -> ClassificationResult:
        if not self.is_loaded() or not text.strip():
            return ClassificationResult(label=UNCLASSIFIED, confidence=0.0, model_version=None)

        proba = self._pipeline.predict_proba([text])[0]
        classes = self._pipeline.classes_
        best_index = proba.argmax()
        label = str(classes[best_index])
        confidence = float(proba[best_index])

        threshold = get_settings().classification_min_confidence
        if confidence < threshold:
            return ClassificationResult(label=UNCLASSIFIED, confidence=confidence, model_version=self._model_version)
        return ClassificationResult(label=label, confidence=confidence, model_version=self._model_version)

    def fit(self, texts: list[str], labels: list[str]) -> TrainingReport:
        from collections import Counter

        min_samples = get_settings().ml_min_training_samples
        n_samples = len(texts)
        n_classes = len(set(labels))

        if n_samples < min_samples:
            return TrainingReport(
                trained=False, target=self.target, n_samples=n_samples, n_classes=n_classes,
                reason=f"insufficient training data: {n_samples} labeled samples, need >= {min_samples}",
            )
        if n_classes < 2:
            return TrainingReport(
                trained=False, target=self.target, n_samples=n_samples, n_classes=n_classes,
                reason=f"insufficient training data: only {n_classes} distinct label(s) present",
            )
        class_counts = Counter(labels)
        if min(class_counts.values()) < 2:
            return TrainingReport(
                trained=False, target=self.target, n_samples=n_samples, n_classes=n_classes,
                reason="insufficient training data: at least one class has fewer than 2 samples",
            )

        from sklearn.metrics import accuracy_score, f1_score
        from sklearn.model_selection import train_test_split

        pipeline = self.build_pipeline()

        stratify = labels if min(class_counts.values()) >= 2 else None
        x_train, x_test, y_train, y_test = train_test_split(
            texts, labels, test_size=0.2, random_state=42, stratify=stratify,
        )
        pipeline.fit(x_train, y_train)
        y_pred = pipeline.predict(x_test)
        accuracy = float(accuracy_score(y_test, y_pred))
        macro_f1 = float(f1_score(y_test, y_pred, average="macro", zero_division=0))

        # Refit on the full labeled set for the artifact that actually ships
        # — the held-out split above exists only to report honest metrics.
        pipeline.fit(texts, labels)
        model_version = f"{self.target}-v{int(time.time())}"
        self._save(pipeline, model_version)

        return TrainingReport(
            trained=True, target=self.target, n_samples=n_samples, n_classes=n_classes,
            accuracy=accuracy, macro_f1=macro_f1, model_version=model_version,
        )

    def build_pipeline(self):
        raise NotImplementedError
