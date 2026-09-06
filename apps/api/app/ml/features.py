"""Shared feature construction for `DifficultyClassifier` (Phase 8), used by
BOTH training (`app/ml/train.py`, on already-persisted `Question` rows) and
live prediction (`app/ai_pipeline/local_extraction/pipeline.py`, on an
in-memory `ParsedQuestion` before anything is persisted). Kept as one
function so train-time and predict-time features can never silently drift
apart — a classic, easy-to-introduce ML bug if each call site built its own
version of "the same" features.
"""

from __future__ import annotations

import re

from app.ml.classifiers.difficulty_classifier import QuestionFeatures

_LATEX_RE = re.compile(r"\\[a-zA-Z]+|\$[^$]+\$")
_DIGIT_RE = re.compile(r"\d")
_MATH_SYMBOL_RE = re.compile(r"[=+\-*/^<>≤≥∫∑√±]")


def build_difficulty_features(
    *,
    stem: str | None,
    option_count: int,
    explanation: str | None,
    chapter: str | None,
    has_table: bool = False,
    has_diagram: bool = False,
) -> QuestionFeatures:
    """`has_table`/`has_diagram` default to False to match every sample the
    currently-shipped model was trained on (train.py has never had a real
    table/diagram signal for historical rows) — a caller with a genuine
    signal (the local pipeline, which really does detect tables/diagrams)
    may pass real values, but this is a real, disclosed train/serve feature
    skew until the model is retrained on data that also carries real
    has_table/has_diagram values, not a bug to silently paper over."""
    stem = stem or ""
    explanation = explanation or ""
    length = max(len(stem), 1)
    return QuestionFeatures(
        stem_length=len(stem),
        option_count=option_count,
        formula_count=len(_LATEX_RE.findall(stem)),
        math_symbol_density=len(_MATH_SYMBOL_RE.findall(stem)) / length,
        numeric_density=len(_DIGIT_RE.findall(stem)) / length,
        has_table=has_table,
        has_diagram=has_diagram,
        chapter=chapter,
        solution_length=len(explanation),
        solution_step_count=explanation.count("\n") + (1 if explanation.strip() else 0),
    )
