"""Chapter classifier — one model per subject (Physics/Chemistry/Botany/
Zoology each has its own chapter vocabulary and label set, so a single
combined model would need "subject" as a feature to disambiguate an
otherwise-identical stem — better handled by training genuinely separate
models, one per subject, than folding subject in as one more TF-IDF token).

Features: TF-IDF word n-grams + character n-grams (chapter-specific jargon
and formula fragments both show up as char n-grams even when the exact word
wasn't in training) + a hand-added "formula token density" feature captured
by simply including any LaTeX in the same text blob the vectorizer sees —
no separate numeric feature pipeline needed for a linear text classifier.
"""

from __future__ import annotations

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion, Pipeline

from app.ml.classifiers.base import BaseClassifier


class ChapterClassifier(BaseClassifier):
    target = "chapter"

    def __init__(self, subject: str) -> None:
        super().__init__()
        self.subject = subject
        # One artifact path per subject — "chapter_classifier_physics.joblib" etc.
        self.target = f"chapter_{subject.lower()}"

    def build_pipeline(self) -> Pipeline:
        return Pipeline([
            ("features", FeatureUnion([
                ("word", TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_df=0.9, sublinear_tf=True)),
                ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2, max_df=0.9)),
            ])),
            ("clf", LogisticRegression(max_iter=1000, class_weight="balanced")),
        ])
