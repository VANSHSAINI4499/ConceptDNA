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

from sqlalchemy.orm import Session

from app.core.db import SessionLocal
from app.ml.classifiers.base import TrainingReport
from app.ml.classifiers.chapter_classifier import ChapterClassifier
from app.ml.classifiers.difficulty_classifier import DifficultyClassifier, QuestionFeatures
from app.ml.classifiers.subject_classifier import SubjectClassifier
from app.ml.features import build_difficulty_features
from app.questions.models import Question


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
    explanation = ""
    if q.extra and isinstance(q.extra, dict):
        explanation = ((q.extra.get("answer_key") or {}).get("explanation")) or ""
    return build_difficulty_features(
        stem=q.stem_text, option_count=len(q.options) if q.options else 0,
        explanation=explanation, chapter=q.chapter,
        # has_table/has_diagram default to False in build_difficulty_features
        # — real for local-engine rows (extra["local_extraction"]["tables"/
        # "diagrams"]), but left at the default here too, matching what this
        # function has always fed the model, so training data stays on one
        # consistent feature distribution rather than mixing eras silently.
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
