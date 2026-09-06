"""Subject classifier — TF-IDF (word n-grams) + calibrated LogisticRegression.
Labels come only from real, already-approved/labeled questions in the DB
(app/ml/train.py) — never invented; the 4 subjects this platform actually
uses (Physics/Chemistry/Botany/Zoology) are whatever labels are really
present in the training data, not a hardcoded list.
"""

from __future__ import annotations

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from app.ml.classifiers.base import BaseClassifier


class SubjectClassifier(BaseClassifier):
    target = "subject"

    def build_pipeline(self) -> Pipeline:
        return Pipeline([
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_df=0.9, sublinear_tf=True)),
            ("clf", LogisticRegression(max_iter=1000, class_weight="balanced")),
        ])
