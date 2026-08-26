"""The Learning DNA engine: per-topic mastery, recomputed synchronously
right after each submitted attempt (app/tests/service.py's
finalize_attempt). See app/analytics/models.py's TopicMastery docstring
for what each field means.

No formula for this exists anywhere in PRD.md/Architecture.md/Design.md
beyond "per-topic mastery model" and "width/opacity encoding confidence"
— this module is where those words become an actual computation. Kept
deliberately simple (no time-decay, no per-difficulty weighting) since
nothing in the spec calls for those; each is a reasonable, easily-swapped
later refinement, not a hidden assumption load-bearing enough to hide.

--- Architecture rule (data-consistency audit, 2026-08-28) ---

    AttemptAnswer / Attempt  = the historical source of truth.
    TopicMastery             = a DERIVED, CACHED snapshot of it — never
                               an independent source of truth in its own
                               right, and never assumed correct without
                               the real attempts that produced it.
    Adaptive Practice        = does its own temporal analysis straight
                               from AttemptAnswer (app/analytics/
                               adaptive_practice.py) precisely because
                               TopicMastery is a single collapsed number
                               and can't answer "recent vs. older" or
                               "regressing vs. improving" — keep it that
                               way; do not make it depend on this cache.

TopicMastery only ever changes two ways: (1) recompute_topic_mastery_for_attempt,
called exactly once per real submitted attempt (finalize_attempt) — the
normal, self-maintaining path; and (2) rebuild_topic_mastery below, an
explicit, on-demand repair tool for the one scenario (1) can't self-heal:
Attempt/AttemptAnswer rows being deleted or altered by something outside
normal application flow (an admin action, a test-data script, direct DB
surgery — nothing in this codebase's own request-handling code ever
deletes them; grep confirms the only db.delete calls anywhere in app/ are
for Option and Bookmark rows, unrelated). When that happens, a
TopicMastery row can describe attempts that no longer exist — rebuild_topic_mastery
is the fix, not a workaround baked into every reader.

Deliberately NOT auto-healed on every read (recommend_difficulty_mix,
get_recovery_missions, GET /analytics/learning-dna all still just trust
whatever's in the table): re-deriving a student's entire mastery on every
request would be the "expensive full-history query on every request" this
architecture explicitly avoids by caching in the first place. Staleness
here is a real but narrow failure mode with a known, explicit fix — not a
reason to give up the cache.
"""

import uuid

from sqlalchemy.orm import Session

from app.analytics.models import TopicMastery
from app.questions.models import Question
from app.tests.models import Attempt, AttemptAnswer

# Beta-ish shrinkage prior: a topic with zero attempts reads as a neutral
# 50%, not 0% or 100%. PRIOR_STRENGTH="worth this many pseudo-observations
# at PRIOR_MEAN" — 4 is weakly informative, converges to the raw accuracy
# ratio within a handful of real attempts rather than dominating it.
PRIOR_MEAN = 0.5
PRIOR_STRENGTH = 4.0

# confidence == 1.0 once a topic has this many attempted questions —
# arbitrary but reasonable: enough to no longer be "one lucky/unlucky
# guess," not so many a student never sees a confident strand.
CONFIDENCE_TARGET = 6.0


def _shrunk_accuracy(correct: int, attempted: int) -> float:
    if attempted == 0:
        return PRIOR_MEAN * 100
    posterior = (correct + PRIOR_STRENGTH * PRIOR_MEAN) / (attempted + PRIOR_STRENGTH)
    return round(posterior * 100, 1)


def _speed_score(topic_avg_seconds: float | None, overall_avg_seconds: float | None) -> float:
    """50 = same pace as the student's own overall average; faster raises
    it toward 100, slower lowers it toward 0. Relative to the student's
    own history, not an absolute benchmark — this project has no NEET-wide
    per-question time norm to compare against, and inventing one would be
    exactly the kind of confident-looking fabrication Rules.md rules out
    elsewhere in this codebase."""
    if not topic_avg_seconds or not overall_avg_seconds:
        return 50.0
    ratio = topic_avg_seconds / overall_avg_seconds
    return round(max(0.0, min(100.0, 50 - (ratio - 1) * 50)), 1)


def _confidence(attempted: int) -> float:
    return round(min(attempted / CONFIDENCE_TARGET, 1.0), 2)


def recompute_topic_mastery_for_attempt(db: Session, attempt: Attempt) -> None:
    """Only ever called for a just-submitted attempt (see finalize_attempt)
    — recomputes mastery for exactly the (subject, topic) pairs that
    attempt touched, from that student's full history on each, not just
    this one attempt's contribution."""
    student_id = attempt.student_id
    question_ids = [tq.question_id for tq in attempt.test.questions]
    if not question_ids:
        return

    touched_questions = db.query(Question).filter(Question.id.in_(question_ids)).all()
    pairs = {(q.subject, q.topic) for q in touched_questions if q.subject and q.topic}
    if not pairs:
        return

    overall_avg_seconds = _overall_avg_time(db, student_id)

    for subject, topic in pairs:
        _recompute_one_topic(db, student_id, subject, topic, overall_avg_seconds)
    db.commit()


def rebuild_topic_mastery(db: Session, student_id: uuid.UUID) -> None:
    """The explicit, on-demand repair path for stale TopicMastery (see
    this module's architecture-rule docstring) — derives every one of
    this student's TopicMastery rows fresh from their current
    AttemptAnswer history, the same computation recompute_topic_mastery_for_attempt
    already does per-attempt, just re-run across every topic they've ever
    touched rather than just one attempt's topics.

    Deterministic and idempotent: it's a pure function of whatever
    Attempt/AttemptAnswer/Question rows currently exist, nothing
    incremental — running it twice in a row produces the same end state,
    and running it on a student with no data at all is a safe no-op.

    Covers both directions of staleness:
      - a topic with real attempts but an out-of-date/missing snapshot
        (recomputed correctly, same as the normal per-attempt path)
      - a topic whose snapshot survives after every backing Attempt was
        deleted (recompute finds zero attempts and deletes the row — see
        _recompute_one_topic)
    That second case is why this scans BOTH the student's existing
    TopicMastery rows and their live attempted-topic set, not just one or
    the other — a stale row with zero current attempts wouldn't be found
    by only looking at current attempts, and a genuinely new topic
    wouldn't be found by only looking at existing rows.

    Scoped strictly to `student_id` — never touches another student's
    rows.
    """
    existing_topics = {
        (subject, topic)
        for subject, topic in db.query(TopicMastery.subject, TopicMastery.topic)
        .filter_by(student_id=student_id)
        .all()
    }
    attempted_topics = {
        (subject, topic)
        for subject, topic in (
            db.query(Question.subject, Question.topic)
            .join(AttemptAnswer, AttemptAnswer.question_id == Question.id)
            .join(Attempt, Attempt.id == AttemptAnswer.attempt_id)
            .filter(
                Attempt.student_id == student_id,
                Attempt.status == "submitted",
                AttemptAnswer.selected_option_id.isnot(None),
                Question.subject.isnot(None),
                Question.topic.isnot(None),
            )
            .distinct()
            .all()
        )
    }

    all_topics = existing_topics | attempted_topics
    if not all_topics:
        return

    overall_avg_seconds = _overall_avg_time(db, student_id)
    for subject, topic in all_topics:
        _recompute_one_topic(db, student_id, subject, topic, overall_avg_seconds)
    db.commit()


def _overall_avg_time(db: Session, student_id: uuid.UUID) -> float | None:
    rows = (
        db.query(AttemptAnswer.time_spent_seconds)
        .join(Attempt, Attempt.id == AttemptAnswer.attempt_id)
        .filter(
            Attempt.student_id == student_id,
            Attempt.status == "submitted",
            AttemptAnswer.selected_option_id.isnot(None),
            AttemptAnswer.time_spent_seconds.isnot(None),
            AttemptAnswer.time_spent_seconds > 0,
        )
        .all()
    )
    times = [r[0] for r in rows]
    return sum(times) / len(times) if times else None


def _recompute_one_topic(
    db: Session,
    student_id: uuid.UUID,
    subject: str,
    topic: str,
    overall_avg_seconds: float | None,
) -> None:
    rows = (
        db.query(AttemptAnswer.is_correct, AttemptAnswer.time_spent_seconds)
        .join(Attempt, Attempt.id == AttemptAnswer.attempt_id)
        .join(Question, Question.id == AttemptAnswer.question_id)
        .filter(
            Attempt.student_id == student_id,
            Attempt.status == "submitted",
            Question.subject == subject,
            Question.topic == topic,
            AttemptAnswer.selected_option_id.isnot(None),
        )
        .all()
    )
    attempted = len(rows)

    mastery = (
        db.query(TopicMastery)
        .filter_by(student_id=student_id, subject=subject, topic=topic)
        .one_or_none()
    )

    if attempted == 0:
        # No real attempts left behind this (subject, topic) — e.g. the
        # Attempt rows that once backed it were deleted outside normal
        # submission flow (see this module's architecture-rule docstring).
        # A cached row with zero real evidence isn't "current data," it's
        # stale data that happens to still be sitting there — delete it
        # rather than silently leaving it (this project doesn't leave
        # look-like-real placeholder rows around). Previously this branch
        # just `return`ed, which is exactly how a topic's mastery could
        # keep describing attempts that no longer existed.
        if mastery is not None:
            db.delete(mastery)
        return

    correct = sum(1 for is_correct, _ in rows if is_correct)
    positive_times = [t for _, t in rows if t is not None and t > 0]
    topic_avg_seconds = sum(positive_times) / len(positive_times) if positive_times else None

    if mastery is None:
        mastery = TopicMastery(student_id=student_id, subject=subject, topic=topic)
        db.add(mastery)

    mastery.accuracy_mastery = _shrunk_accuracy(correct, attempted)
    mastery.speed_mastery = _speed_score(topic_avg_seconds, overall_avg_seconds)
    mastery.confidence = _confidence(attempted)
    mastery.questions_attempted = attempted
    mastery.questions_correct = correct


# --- Phase 8 (phases_of_question.md): personalization consumes this
# module's own mastery data to pick a default difficulty mix, rather than
# a student always having to already know a good one (or the product
# offering one fixed sequence). Thresholds intentionally mirror
# app/recovery_engine/service.py's WEAK_ACCURACY_THRESHOLD/MIN_CONFIDENCE
# — a topic reads as "weak" the same way whether the decision is
# "recommend a recovery mission" or "skew this practice set easier."

STRONG_ACCURACY_THRESHOLD = 75.0
WEAK_ACCURACY_THRESHOLD = 60.0
MIN_CONFIDENCE_FOR_PERSONALIZATION = 0.5

# Same balanced split already used elsewhere as a sane default (e.g.
# bookmarks-client.tsx's "Practice Similar" fallback) — not a new,
# arbitrary number.
DEFAULT_DIFFICULTY_MIX = {"easy": 0.3, "medium": 0.5, "hard": 0.2}
# More reinforcement at the easy/medium end for a topic the student is
# genuinely still weak in.
WEAK_TOPIC_DIFFICULTY_MIX = {"easy": 0.6, "medium": 0.3, "hard": 0.1}
# Fewer easy questions, more hard ones, for a topic the student has
# already demonstrated real strength in — "stop getting beginner-level
# questions from it" (Phase 8's own wording).
STRONG_TOPIC_DIFFICULTY_MIX = {"easy": 0.1, "medium": 0.4, "hard": 0.5}


def recommend_difficulty_mix(
    db: Session, student_id: uuid.UUID, subject: str, topic: str | None
) -> dict[str, float]:
    """The default difficulty mix for a practice session the caller
    didn't already pin one for (see app/tests/service.py's generate_test
    practice branch — only used when PracticeConfig.difficulty_mix is
    omitted). Derived from this student's own real TopicMastery, never a
    single hardcoded sequence: two students with different histories on
    the same topic get different mixes back.

    Falls back to the same balanced default the rest of the product
    already uses when there's no mastery row yet, or not enough real
    attempts to trust the signal (confidence below
    MIN_CONFIDENCE_FOR_PERSONALIZATION) — a brand-new topic is treated as
    "not yet known to be weak or strong," not assumed to be either.
    """
    query = db.query(TopicMastery).filter_by(student_id=student_id, subject=subject)
    if topic:
        query = query.filter_by(topic=topic)
    mastery_rows = query.all()

    confident_rows = [m for m in mastery_rows if m.confidence >= MIN_CONFIDENCE_FOR_PERSONALIZATION]
    if not confident_rows:
        return dict(DEFAULT_DIFFICULTY_MIX)

    avg_accuracy = sum(m.accuracy_mastery for m in confident_rows) / len(confident_rows)
    if avg_accuracy >= STRONG_ACCURACY_THRESHOLD:
        return dict(STRONG_TOPIC_DIFFICULTY_MIX)
    if avg_accuracy < WEAK_ACCURACY_THRESHOLD:
        return dict(WEAK_TOPIC_DIFFICULTY_MIX)
    return dict(DEFAULT_DIFFICULTY_MIX)
