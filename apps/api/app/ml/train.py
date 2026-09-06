"""LOCAL_EXTRACTION_PIPELINE.md Phase 8 — training CLI.

    python -m app.ml.train --target subject
    python -m app.ml.train --target chapter
    python -m app.ml.train --target difficulty
    python -m app.ml.train --target all

Exports labeled questions from the real database, trains, reports
accuracy/macro-F1 on a held-out split, writes a versioned artifact. Never
trains below `settings.ml_min_training_samples` — reports "insufficient
training data" honestly instead (see app/ml/classifiers/base.py).
"""

from __future__ import annotations

import argparse
import re

from sqlalchemy.orm import Session

from app.core.db import SessionLocal
from app.ml.classifiers.base import TrainingReport
from app.ml.classifiers.chapter_classifier import ChapterClassifier
from app.ml.classifiers.difficulty_classifier import DifficultyClassifier, QuestionFeatures
from app.ml.classifiers.subject_classifier import SubjectClassifier
from app.questions.models import Question

_LATEX_RE = re.compile(r"\\[a-zA-Z]+|\$[^$]+\$")
_DIGIT_RE = re.compile(r"\d")
_MATH_SYMBOL_RE = re.compile(r"[=+\-*/^<>≤≥∫∑√±]")


def _print_report(report: TrainingReport) -> None:
    if not report.trained:
        print(f"[{report.target}] NOT TRAINED — {report.reason} "
              f"(n_samples={report.n_samples}, n_classes={report.n_classes})")
        return
    print(
        f"[{report.target}] trained on {report.n_samples} samples, {report.n_classes} classes — "
        f"accuracy={report.accuracy:.3f} macro_f1={report.macro_f1:.3f} "
        f"model_version={report.model_version}"
    )


def train_subject(db: Session) -> TrainingReport:
    rows = (
        db.query(Question.stem_text, Question.subject)
        .filter(Question.subject.isnot(None), Question.stem_text.isnot(None), Question.is_retired.is_(False))
        .all()
    )
    texts = [r[0] for r in rows if r[0] and r[0].strip()]
    labels = [r[1] for r in rows if r[0] and r[0].strip()]
    return SubjectClassifier().fit(texts, labels)


def train_chapter(db: Session, subject: str) -> TrainingReport:
    rows = (
        db.query(Question.stem_text, Question.chapter)
        .filter(
            Question.subject == subject, Question.chapter.isnot(None),
            Question.stem_text.isnot(None), Question.is_retired.is_(False),
        )
        .all()
    )
    texts = [r[0] for r in rows if r[0] and r[0].strip()]
    labels = [r[1] for r in rows if r[0] and r[0].strip()]
    return ChapterClassifier(subject).fit(texts, labels)


def _question_to_features(q: Question) -> QuestionFeatures:
    stem = q.stem_text or ""
    explanation = ""
    if q.extra and isinstance(q.extra, dict):
        explanation = ((q.extra.get("answer_key") or {}).get("explanation")) or ""
    length = max(len(stem), 1)
    return QuestionFeatures(
        stem_length=len(stem),
        option_count=len(q.options) if q.options else 0,
        formula_count=len(_LATEX_RE.findall(stem)),
        math_symbol_density=len(_MATH_SYMBOL_RE.findall(stem)) / length,
        numeric_density=len(_DIGIT_RE.findall(stem)) / length,
        has_table=False,  # not yet persisted for historical rows — honest default, not a guess
        has_diagram=False,
        chapter=q.chapter,
        solution_length=len(explanation),
        solution_step_count=explanation.count("\n") + (1 if explanation.strip() else 0),
    )


def train_difficulty(db: Session) -> TrainingReport:
    rows = (
        db.query(Question)
        .filter(Question.difficulty.isnot(None), Question.stem_text.isnot(None), Question.is_retired.is_(False))
        .all()
    )
    features = [_question_to_features(q) for q in rows]
    labels = [q.difficulty for q in rows]
    return DifficultyClassifier().fit(features, labels)


def main() -> None:
    parser = argparse.ArgumentParser(description="Train a local classifier from real labeled DB data.")
    parser.add_argument("--target", choices=["subject", "chapter", "difficulty", "all"], required=True)
    args = parser.parse_args()

    db = SessionLocal()
    try:
        if args.target in ("subject", "all"):
            _print_report(train_subject(db))
        if args.target in ("chapter", "all"):
            subjects = [r[0] for r in db.query(Question.subject).filter(Question.subject.isnot(None)).distinct().all()]
            for subject in subjects:
                _print_report(train_chapter(db, subject))
        if args.target in ("difficulty", "all"):
            _print_report(train_difficulty(db))
    finally:
        db.close()


if __name__ == "__main__":
    main()
