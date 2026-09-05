"""Recovery Engine (Phase 6, Phases.md): "targeted practice from weak
topics." Reuses Phase 5's TopicMastery entirely — no new persisted
state here, this is a ranking/selection policy over data that already
exists, computed fresh per request (same pattern as the dashboard's
existing "Next Best Step").
"""

import uuid

from sqlalchemy import func, tuple_
from sqlalchemy.orm import Session

from app.analytics.models import TopicMastery
from app.auth.models import Profile
from app.questions.models import Question
from app.recovery_engine.schemas import RecoveryMission, RecoveryMissionsResponse
from app.tests.service import StudentStandardNotSetError

# Below this many attempted questions, a low accuracy reading is as
# likely to be a small-sample fluke as a real weakness — matches half of
# mastery.py's own CONFIDENCE_TARGET (6), so "confident enough to act on"
# lines up with "confident enough to display" rather than picking a new
# unrelated threshold.
MIN_CONFIDENCE = 0.5

# accuracy_mastery is already Bayesian-shrunk (see app/analytics/mastery.py)
# — below this reads as a genuine, not sample-noise, weak spot.
WEAK_ACCURACY_THRESHOLD = 60.0

MAX_MISSIONS = 5

IDEAL_MISSION_QUESTIONS = 10
# Below this many approved questions on the exact topic, a practice
# session isn't worth generating — not enough to feel like a real drill.
MIN_MISSION_QUESTIONS = 3


def _reason(m: TopicMastery) -> str:
    return f"{round(m.accuracy_mastery)}% accuracy across {m.questions_attempted} attempted questions"


def _approved_inventory_by_topic(
    db: Session, standard: str, subjects_and_topics: list[tuple[str, str]]
) -> dict[tuple[str, str], dict[str, int]]:
    """Batched form of a per-(subject, topic) approved-question count —
    one grouped query for every weak topic instead of one query each,
    since a student can have many weak topics per request."""
    if not subjects_and_topics:
        return {}
    rows = (
        db.query(Question.subject, Question.topic, Question.difficulty, func.count(Question.id))
        .filter(
            Question.status == "approved", Question.is_retired.is_(False),
            Question.standard == standard,
            tuple_(Question.subject, Question.topic).in_(subjects_and_topics),
        )
        .group_by(Question.subject, Question.topic, Question.difficulty)
        .all()
    )
    inventory: dict[tuple[str, str], dict[str, int]] = {}
    for subject, topic, difficulty, count in rows:
        if not difficulty:
            continue
        inventory.setdefault((subject, topic), {})[difficulty] = count
    return inventory


def _suggested_session(inventory: dict[str, int]) -> tuple[int, dict[str, float]] | None:
    """A narrow topic (this bank averages a handful of questions per exact
    topic, not per chapter) usually can't support a fixed mixed-difficulty
    split — confirmed live: one real topic had 4 approved questions total,
    3 easy/1 medium/0 hard, and the standard 30/50/20 mix asked for 5
    medium alone. Single-bucket on whichever difficulty has the most
    supply, capped at real availability, guarantees generate_test can
    always satisfy what this recommends — never a mission that leads to
    an "insufficient questions" dead end."""
    if not inventory:
        return None
    # The single bucket can only ever draw from whichever difficulty has
    # the most supply — gate on THAT number, not the total across all
    # difficulties (a 2 easy + 2 medium topic has 4 "total" but can't
    # actually fill a >2-question single-bucket session from either one).
    best_difficulty = max(inventory, key=lambda d: inventory[d])
    count = min(IDEAL_MISSION_QUESTIONS, inventory[best_difficulty])
    if count < MIN_MISSION_QUESTIONS:
        return None
    return count, {best_difficulty: 1.0}


def get_recovery_missions(db: Session, student_id: uuid.UUID) -> RecoveryMissionsResponse:
    # Phase 9 (QUESTION-BANK-PIPELINE-PLAN.md): raised loudly, never a
    # silent empty-missions response that would look identical to "no weak
    # topics yet" — see StudentStandardNotSetError's own docstring.
    student = db.get(Profile, student_id)
    if student is None or student.standard is None:
        raise StudentStandardNotSetError(student_id)
    standard = student.standard

    all_rows = db.query(TopicMastery).filter_by(student_id=student_id).all()
    weak = [
        m for m in all_rows if m.confidence >= MIN_CONFIDENCE and m.accuracy_mastery < WEAK_ACCURACY_THRESHOLD
    ]
    weak.sort(key=lambda m: (m.accuracy_mastery, -m.confidence))

    inventory_by_topic = _approved_inventory_by_topic(db, standard, [(m.subject, m.topic) for m in weak])

    missions: list[RecoveryMission] = []
    for m in weak:
        if len(missions) >= MAX_MISSIONS:
            break
        session = _suggested_session(inventory_by_topic.get((m.subject, m.topic), {}))
        if session is None:
            # Genuinely weak, but not enough approved question inventory
            # yet to build a real practice session — skip rather than
            # recommend a mission that can't actually be started.
            continue
        count, difficulty_mix = session
        missions.append(
            RecoveryMission(
                subject=m.subject,
                topic=m.topic,
                accuracy_mastery=m.accuracy_mastery,
                confidence=m.confidence,
                questions_attempted=m.questions_attempted,
                questions_correct=m.questions_correct,
                reason=_reason(m),
                suggested_count=count,
                suggested_difficulty_mix=difficulty_mix,
            )
        )

    return RecoveryMissionsResponse(missions=missions, has_data=len(all_rows) > 0)
