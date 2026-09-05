"""Adaptive Practice selection ("AI Recommended") — phases_of_question.md
addendum, approved 2026-08-28. Practice ONLY: Milestone
(app/tests/service.py's generate_milestone_test) and Mock (the "mock"
branch of generate_test) never call anything in this module and are
untouched by it — both must stay standardized, uncurated, exam-style
selections (see the approved design decisions this file implements).

Reached from generate_test's practice branch only when the caller pinned
neither a topic nor a difficulty_mix (see PracticeConfig) — i.e. the
student chose "AI Recommended" rather than a specific topic or a manual
difficulty split.

No new table, no migration: every signal below is derived live from
Attempt/AttemptAnswer/Question/TestQuestion — the same rows Phase 7's
exposure tracking and Phase 8's recommend_difficulty_mix already read.
TopicMastery itself is a *snapshot* (overwritten on every recompute), so
it can't answer "was this topic weak a month ago vs. now" — that's why
this module queries AttemptAnswer directly instead, ordered by
answered_at, rather than reading TopicMastery's already-collapsed number.

Six separated responsibilities, per explicit instruction (not one giant
function):
    1. compute_topic_performance_profile — per-topic real signal extraction
    2. score_weakness_priority           — normalized weighted formula
    3. _has_sufficient_subject_evidence  — the baseline-vs-adaptive guard
    4. allocate_practice_pools           — split the requested count across
                                            weak / recent-mistake / explore /
                                            maintain (or the baseline split)
    5. select_adaptive_practice_questions — orchestrates 1-4 and draws real
                                             Question rows
    6. _draw_with_fallback_expansion      — the tiered fallback cascade,
                                             used by (5) for every pool
"""

import random
import uuid
from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy.orm import Session

from app.analytics.mastery import (
    DEFAULT_DIFFICULTY_MIX,
    STRONG_ACCURACY_THRESHOLD,
    WEAK_ACCURACY_THRESHOLD,
)
from app.questions.models import Question
from app.tests.models import Attempt, AttemptAnswer, Test, TestQuestion
from app.tests.service import (
    InsufficientQuestionsError,
    _bucket_counts,
    _candidates,
    _normalize_weights,
    _partition_seen,
    _sample_preferring_unseen,
)

# --- Recency window (named per explicit instruction — never inline a
# literal 5 anywhere else in this module or its callers). ---
RECENT_ATTEMPTS_WINDOW = 5

# --- Evidence-sufficiency guards (approved decision #5): personalization
# only kicks in once there's enough real signal to trust; below these
# floors, a topic (or the whole subject) is treated as "not yet known,"
# never confidently mislabeled weak or strong. ---
MIN_ATTEMPTS_FOR_ADAPTIVE_SUBJECT = 20  # subject-wide total before the adaptive split replaces the baseline one
MIN_ATTEMPTS_FOR_TOPIC_CONFIDENCE = 3  # per-topic floor before that topic's own score is trusted

# --- Baseline distribution — insufficient subject-wide evidence. ---
BASELINE_POOL_WEIGHTS = {
    "exploration": 0.30,
    "coverage": 0.40,
    "light_targeting": 0.30,
}

# --- Adaptive distribution — sufficient subject-wide evidence. ---
ADAPTIVE_POOL_WEIGHTS = {
    "weak": 0.50,
    "recent_mistakes": 0.20,
    "exploration": 0.20,
    "maintenance": 0.10,
}

# --- Weakness score weights — every input is normalized to 0-1 before
# combining (never raw seconds mixed with a raw percentage), then summed
# with these weights. (A literal product of every factor, as one reading
# of the original spec's formula layout could suggest, was considered and
# rejected: a single zero factor would collapse the whole score, which is
# numerically fragile and not what "make weights configurable" implies.) ---
WEAKNESS_SCORE_WEIGHTS = {
    "accuracy": 0.35,
    "recent_mistakes": 0.20,
    "difficulty_failure": 0.20,
    "time_inefficiency": 0.10,
    "regression": 0.15,
}

MAX_WEAK_TOPICS_PER_SET = 5  # matches app.recovery_engine.service's own MAX_MISSIONS precedent
MAX_RECENT_MISTAKE_TOPICS = 5
MAX_EXPLORATION_TOPICS = 4
MAX_MAINTENANCE_TOPICS = 4


@dataclass
class TopicPerformanceProfile:
    """One topic's real, derived-live performance signal — never stored,
    always recomputed from Attempt/AttemptAnswer/Question."""

    subject: str
    topic: str
    chapter: str | None
    total_attempted: int
    total_correct: int
    overall_accuracy: float  # 0-100, raw (not TopicMastery's Bayesian-shrunk figure — this wants the real recent signal)
    recent_accuracy: float | None  # over the last RECENT_ATTEMPTS_WINDOW answers; None if zero attempts
    older_accuracy: float | None  # over whatever came before that window; None if not enough history to compare
    trend: float  # recent - older; positive = improving, negative = regressing, 0.0 if not comparable
    difficulty_accuracy: dict[str, float | None] = field(default_factory=dict)  # {"easy":.., "medium":.., "hard":..}
    avg_time_seconds: float | None = None
    recent_avg_time_seconds: float | None = None
    recent_mistake_count: int = 0
    last_attempted_at: datetime | None = None
    exposure_count: int = 0  # distinct questions from this topic already shown to this student, any test type
    has_sufficient_confidence: bool = False  # total_attempted >= MIN_ATTEMPTS_FOR_TOPIC_CONFIDENCE


def compute_topic_performance_profile(
    db: Session,
    student_id: uuid.UUID,
    subject: str,
    topic: str,
    chapter: str | None,
    seen_question_ids: set[uuid.UUID],
    *,
    recent_window: int = RECENT_ATTEMPTS_WINDOW,
    min_topic_confidence: int = MIN_ATTEMPTS_FOR_TOPIC_CONFIDENCE,
) -> TopicPerformanceProfile:
    """Recent-vs-overall accuracy, difficulty-tier breakdown, time
    normalization, and exposure — all derived from real AttemptAnswer
    rows, ordered newest-first so "recent" is the actual last K answers,
    not an arbitrary recomputed snapshot."""
    rows = (
        db.query(
            AttemptAnswer.is_correct,
            AttemptAnswer.time_spent_seconds,
            AttemptAnswer.answered_at,
            Question.difficulty,
        )
        .join(Attempt, Attempt.id == AttemptAnswer.attempt_id)
        .join(Question, Question.id == AttemptAnswer.question_id)
        .filter(
            Attempt.student_id == student_id,
            Attempt.status == "submitted",
            Question.subject == subject,
            Question.topic == topic,
            AttemptAnswer.selected_option_id.isnot(None),
        )
        .order_by(AttemptAnswer.answered_at.desc())
        .all()
    )

    topic_question_ids = {
        row[0]
        for row in db.query(Question.id)
        .filter(
            Question.status == "approved",
            Question.is_retired.is_(False),
            Question.subject == subject,
            Question.topic == topic,
        )
        .all()
    }
    exposure_count = len(topic_question_ids & seen_question_ids)

    total_attempted = len(rows)
    if total_attempted == 0:
        return TopicPerformanceProfile(
            subject=subject, topic=topic, chapter=chapter,
            total_attempted=0, total_correct=0, overall_accuracy=0.0,
            recent_accuracy=None, older_accuracy=None, trend=0.0,
            exposure_count=exposure_count, has_sufficient_confidence=False,
        )

    def _accuracy(subset: list) -> float | None:
        return round(sum(1 for r in subset if r[0]) / len(subset) * 100, 1) if subset else None

    def _avg_time(subset: list) -> float | None:
        times = [r[1] for r in subset if r[1] and r[1] > 0]
        return sum(times) / len(times) if times else None

    recent_rows = rows[:recent_window]
    older_rows = rows[recent_window:]

    total_correct = sum(1 for r in rows if r[0])
    overall_accuracy = round(total_correct / total_attempted * 100, 1)
    recent_accuracy = _accuracy(recent_rows)
    older_accuracy = _accuracy(older_rows) if older_rows else None
    trend = (
        round(recent_accuracy - older_accuracy, 1)
        if recent_accuracy is not None and older_accuracy is not None
        else 0.0
    )

    difficulty_accuracy: dict[str, float | None] = {}
    for difficulty in ("easy", "medium", "hard"):
        subset = [r for r in rows if r[3] == difficulty]
        difficulty_accuracy[difficulty] = _accuracy(subset)

    return TopicPerformanceProfile(
        subject=subject, topic=topic, chapter=chapter,
        total_attempted=total_attempted, total_correct=total_correct, overall_accuracy=overall_accuracy,
        recent_accuracy=recent_accuracy, older_accuracy=older_accuracy, trend=trend,
        difficulty_accuracy=difficulty_accuracy,
        avg_time_seconds=_avg_time(rows), recent_avg_time_seconds=_avg_time(recent_rows),
        recent_mistake_count=sum(1 for r in recent_rows if not r[0]),
        last_attempted_at=rows[0][2],
        exposure_count=exposure_count,
        has_sufficient_confidence=total_attempted >= min_topic_confidence,
    )


def score_weakness_priority(
    profile: TopicPerformanceProfile,
    weights: dict[str, float] = WEAKNESS_SCORE_WEIGHTS,
    *,
    recent_window: int = RECENT_ATTEMPTS_WINDOW,
) -> float:
    """Higher = more in need of reinforcement. Every input normalized to
    0-1 before combining. Returns 0.0 for a topic with no attempts at all
    (nothing to prioritize). Callers must check has_sufficient_confidence
    themselves before treating this as a *confident* weak/strong label
    (approved guard #5) — this still returns a number for an
    under-confident profile, which the baseline allocator's
    "light_targeting" pool uses as a soft, non-confident nudge, not a
    diagnosis.
    """
    if profile.total_attempted == 0:
        return 0.0

    recent_accuracy = profile.recent_accuracy if profile.recent_accuracy is not None else profile.overall_accuracy
    accuracy_component = 1.0 - (recent_accuracy / 100.0)

    mistake_component = min(1.0, profile.recent_mistake_count / recent_window)

    hard_tier_accuracies = [
        acc for diff, acc in profile.difficulty_accuracy.items() if diff in ("medium", "hard") and acc is not None
    ]
    difficulty_component = (
        1.0 - (sum(hard_tier_accuracies) / len(hard_tier_accuracies) / 100.0) if hard_tier_accuracies else 0.0
    )

    # Ratio-based, unit-free — never seconds compared directly against a
    # percentage (same normalization principle as mastery.py's _speed_score).
    time_component = 0.0
    if profile.recent_avg_time_seconds and profile.avg_time_seconds:
        ratio = profile.recent_avg_time_seconds / profile.avg_time_seconds
        time_component = max(0.0, min(1.0, ratio - 1.0))

    # Only positive when trend is negative (getting worse) — an improving
    # topic contributes 0 here, not a negative priority (handled instead
    # by accuracy_component naturally dropping as recent_accuracy rises).
    regression_component = max(0.0, min(1.0, -profile.trend / 100.0))

    return round(
        weights["accuracy"] * accuracy_component
        + weights["recent_mistakes"] * mistake_component
        + weights["difficulty_failure"] * difficulty_component
        + weights["time_inefficiency"] * time_component
        + weights["regression"] * regression_component,
        4,
    )


def _has_sufficient_subject_evidence(
    profiles: dict[str, TopicPerformanceProfile],
    min_adaptive_subject: int = MIN_ATTEMPTS_FOR_ADAPTIVE_SUBJECT,
) -> bool:
    """The baseline-vs-adaptive guard (approved #5): summed across every
    topic in the subject, not per-topic — a student could be confident on
    one topic and clueless on the rest; the SUBJECT as a whole needs
    enough real attempts before strong personalization replaces the
    baseline strategy."""
    return sum(p.total_attempted for p in profiles.values()) >= min_adaptive_subject


def _reinforcement_difficulty_mix(profile: TopicPerformanceProfile) -> dict[str, float]:
    """Weights each difficulty tier inversely to the student's own
    accuracy on it — the tier they do worst on gets proportionally more
    questions (e.g. Easy 90% / Medium 55% / Hard 25% -> mostly
    medium/hard). Falls back to the shared DEFAULT_DIFFICULTY_MIX
    (app.analytics.mastery) when there's no per-difficulty data yet."""
    known = {d: acc for d, acc in profile.difficulty_accuracy.items() if acc is not None}
    if not known:
        return dict(DEFAULT_DIFFICULTY_MIX)
    inverse = {d: max(1.0, 100.0 - acc) for d, acc in known.items()}
    return _normalize_weights(inverse)


def _split_count_across_topics(
    total: int,
    topic_weights: dict[str, float],
    pool: str,
    topics_by_name: dict[str, str | None],
) -> list[dict]:
    """Turns a pool's total count + per-topic weight into concrete
    (pool, subject-scoped topic, chapter, count) draw instructions, using
    the same largest-remainder rounding (_bucket_counts) every other
    allocation in this codebase already uses — not a new rounding scheme."""
    if total <= 0 or not topic_weights:
        return []
    normalized = _normalize_weights(topic_weights)
    counts = _bucket_counts(total, normalized)
    return [
        {"pool": pool, "chapter": topics_by_name.get(topic), "topic": topic, "difficulty": None, "count": n}
        for topic, n in counts.items()
        if n > 0
    ]


def allocate_practice_pools(
    count: int,
    profiles: dict[str, TopicPerformanceProfile],
    topics_by_name: dict[str, str | None],
    *,
    adaptive_weights: dict[str, float] = ADAPTIVE_POOL_WEIGHTS,
    baseline_weights: dict[str, float] = BASELINE_POOL_WEIGHTS,
    weakness_weights: dict[str, float] = WEAKNESS_SCORE_WEIGHTS,
    min_adaptive_subject: int = MIN_ATTEMPTS_FOR_ADAPTIVE_SUBJECT,
    max_weak_topics: int = MAX_WEAK_TOPICS_PER_SET,
    max_recent_mistake_topics: int = MAX_RECENT_MISTAKE_TOPICS,
    max_exploration_topics: int = MAX_EXPLORATION_TOPICS,
    max_maintenance_topics: int = MAX_MAINTENANCE_TOPICS,
) -> tuple[list[dict], str]:
    """Splits `count` into concrete draw instructions — WHICH topics/
    difficulty to draw from and how many, never which specific questions
    (that's _draw_with_fallback_expansion's job). Returns (slices,
    strategy) where strategy is "adaptive" or "baseline", so the caller
    can record which one actually ran.

    Every weight/threshold defaults to this module's own shipped
    constant — a caller that passes nothing behaves identically to before
    the Adaptive Engine admin config (app/adaptive_engine) existed.
    """
    if _has_sufficient_subject_evidence(profiles, min_adaptive_subject):
        return (
            _allocate_adaptive_pools(
                count, profiles, topics_by_name, weights=adaptive_weights, weakness_weights=weakness_weights,
                max_weak_topics=max_weak_topics, max_recent_mistake_topics=max_recent_mistake_topics,
                max_exploration_topics=max_exploration_topics, max_maintenance_topics=max_maintenance_topics,
            ),
            "adaptive",
        )
    return (
        _allocate_baseline_pools(count, profiles, topics_by_name, weights=baseline_weights, weakness_weights=weakness_weights),
        "baseline",
    )


def _allocate_adaptive_pools(
    count: int,
    profiles: dict[str, TopicPerformanceProfile],
    topics_by_name: dict[str, str | None],
    *,
    weights: dict[str, float] = ADAPTIVE_POOL_WEIGHTS,
    weakness_weights: dict[str, float] = WEAKNESS_SCORE_WEIGHTS,
    max_weak_topics: int = MAX_WEAK_TOPICS_PER_SET,
    max_recent_mistake_topics: int = MAX_RECENT_MISTAKE_TOPICS,
    max_exploration_topics: int = MAX_EXPLORATION_TOPICS,
    max_maintenance_topics: int = MAX_MAINTENANCE_TOPICS,
) -> list[dict]:
    pool_counts = _bucket_counts(count, weights)
    confident = {t: p for t, p in profiles.items() if p.has_sufficient_confidence}

    slices: list[dict] = []
    leftover = 0  # redistributed to exploration when a pool has nothing eligible

    # WEAK — ranked by weakness score, proportional split, each topic's own
    # sub-count further split across difficulty tiers by where it
    # specifically struggles (Easy/Medium/Hard breakdown).
    weak_ranked = sorted(
        confident.items(), key=lambda kv: score_weakness_priority(kv[1], weakness_weights), reverse=True
    )
    weak_topics = [
        (t, p) for t, p in weak_ranked if score_weakness_priority(p, weakness_weights) > 0
    ][:max_weak_topics]
    if weak_topics:
        weak_slices = _split_count_across_topics(
            pool_counts["weak"], {t: score_weakness_priority(p, weakness_weights) for t, p in weak_topics},
            "weak", topics_by_name,
        )
        for s in weak_slices:
            topic_count = s.pop("count")
            profile = dict(weak_topics)[s["topic"]]
            diff_counts = _bucket_counts(topic_count, _reinforcement_difficulty_mix(profile))
            for difficulty, n in diff_counts.items():
                if n > 0:
                    slices.append({**s, "difficulty": difficulty, "count": n})
    else:
        leftover += pool_counts["weak"]

    # RECENT MISTAKES — topics with real recent wrong answers, proportional
    # to how many; deliberately not required to be "confident" (a topic
    # with just 2 attempts, both wrong, is still worth reinforcing).
    mistake_topics = sorted(
        ((t, p) for t, p in profiles.items() if p.recent_mistake_count > 0),
        key=lambda kv: kv[1].recent_mistake_count, reverse=True,
    )[:max_recent_mistake_topics]
    if mistake_topics:
        slices += _split_count_across_topics(
            pool_counts["recent_mistakes"], {t: p.recent_mistake_count for t, p in mistake_topics},
            "recent_mistakes", topics_by_name,
        )
    else:
        leftover += pool_counts["recent_mistakes"]

    # EXPLORATION — topics with little or no history, evenly split, so the
    # profile keeps broadening rather than narrowing onto only what's
    # already been measured.
    under_explored = [t for t, p in profiles.items() if not p.has_sufficient_confidence]
    under_explored += [t for t in topics_by_name if t not in profiles]
    under_explored = under_explored[:max_exploration_topics] or list(topics_by_name)[:max_exploration_topics]
    exploration_budget = pool_counts["exploration"] + leftover
    leftover = 0
    if under_explored:
        slices += _split_count_across_topics(
            exploration_budget, {t: 1.0 for t in under_explored}, "exploration", topics_by_name
        )
    else:
        leftover += exploration_budget

    # MAINTENANCE — genuinely strong topics, skewed harder so a mastered
    # topic stops receiving beginner questions (same principle as Phase
    # 8's STRONG_TOPIC_DIFFICULTY_MIX, applied per-topic here).
    strong_topics = [
        (t, p) for t, p in confident.items()
        if (p.recent_accuracy if p.recent_accuracy is not None else p.overall_accuracy) >= STRONG_ACCURACY_THRESHOLD
    ][:max_maintenance_topics]
    maintenance_budget = pool_counts["maintenance"] + leftover
    if strong_topics:
        maint_slices = _split_count_across_topics(
            maintenance_budget, {t: 1.0 for t, _ in strong_topics}, "maintenance", topics_by_name
        )
        for s in maint_slices:
            s["difficulty"] = "hard"
        slices += maint_slices
    elif under_explored:
        # No strong topics yet — fold this budget into exploration rather
        # than dropping it silently.
        slices += _split_count_across_topics(
            maintenance_budget, {t: 1.0 for t in under_explored}, "exploration", topics_by_name
        )

    return slices


def _allocate_baseline_pools(
    count: int,
    profiles: dict[str, TopicPerformanceProfile],
    topics_by_name: dict[str, str | None],
    *,
    weights: dict[str, float] = BASELINE_POOL_WEIGHTS,
    weakness_weights: dict[str, float] = WEAKNESS_SCORE_WEIGHTS,
) -> list[dict]:
    """Insufficient subject-wide evidence (approved guard #5): genuinely
    random/unbiased coverage, with only a *light*, non-confident nudge
    from whatever thin signal exists — never a confident weak/strong
    label off a handful of attempts."""
    pool_counts = _bucket_counts(count, weights)
    all_topics = list(topics_by_name)
    if not all_topics:
        return []

    equal_weights = {t: 1.0 for t in all_topics}
    slices = _split_count_across_topics(pool_counts["exploration"], equal_weights, "exploration", topics_by_name)
    slices += _split_count_across_topics(pool_counts["coverage"], equal_weights, "coverage", topics_by_name)

    thin_signal = {
        t: max(0.1, score_weakness_priority(p, weakness_weights))
        for t, p in profiles.items() if p.total_attempted > 0
    }
    light_targeting_weights = thin_signal or equal_weights
    slices += _split_count_across_topics(
        pool_counts["light_targeting"], light_targeting_weights, "light_targeting", topics_by_name
    )
    return slices


def _list_approved_topics(db: Session, standard: str, subject: str, chapter: str | None) -> dict[str, str | None]:
    """Every distinct topic with real approved-question coverage in this
    standard+subject (optionally narrowed to one chapter, matching whatever
    scope the student already picked) — topic -> its chapter. Standard-
    filtered (Phase 9) — without it, a student could be shown a topic here
    that has coverage in the bank overall but none for their own standard,
    then hit "insufficient questions" the moment they picked it."""
    query = db.query(Question.topic, Question.chapter).filter(
        Question.status == "approved", Question.is_retired.is_(False),
        Question.standard == standard, Question.subject == subject,
        Question.topic.isnot(None),
    )
    if chapter:
        query = query.filter(Question.chapter == chapter)
    topics: dict[str, str | None] = {}
    for topic, topic_chapter in query.distinct().all():
        topics.setdefault(topic, topic_chapter)
    return topics


def _draw_with_fallback_expansion(
    db: Session,
    *,
    standard: str,
    subject: str,
    chapter: str | None,
    topic: str | None,
    difficulty: str | None,
    count: int,
    exclude_question_ids: list[uuid.UUID],
    seen_question_ids: set[uuid.UUID],
    context: str,
) -> list[Question]:
    """The approved 4-tier fallback cascade — widens SCOPE before ever
    allowing a repeat (a broader-but-still-unseen question beats a narrow
    repeat, per explicit instruction):

        1. subject + chapter + topic + difficulty  (exact request)
        2. subject + chapter (topic dropped)         — "expand to the chapter"
        3. subject only (chapter/topic dropped)      — "expand to related
           concepts", APPROXIMATED as same-subject broadening. This is a
           documented simplification, not real semantic relatedness — a
           future concept/embedding relationship layer only needs to
           replace THIS tier's candidate query (swap the plain
           subject-wide _candidates call for one that queries an actual
           relatedness graph) without touching tiers 1/2/4 or any of the
           pool-allocation logic above.
        4. subject only, difficulty dropped too      — "adjust difficulty"

    Only once every tier's UNSEEN supply is exhausted does this fall back
    to a repeat — starting from the broadest tier's seen pool, via the
    existing _sample_preferring_unseen (Phase 7), which logs it exactly
    like every other selection path already does. Reuses _candidates/
    _partition_seen/_sample_preferring_unseen from app.tests.service
    rather than reimplementing them.
    """
    tiers = [
        {"chapter": chapter, "topic": topic, "difficulty": difficulty},
        {"chapter": chapter, "topic": None, "difficulty": difficulty},
        {"chapter": None, "topic": None, "difficulty": difficulty},
        {"chapter": None, "topic": None, "difficulty": None},
    ]
    deduped: list[dict] = []
    seen_keys = set()
    for t in tiers:
        key = (t["chapter"], t["topic"], t["difficulty"])
        if key not in seen_keys:
            seen_keys.add(key)
            deduped.append(t)

    selected: list[Question] = []
    already_excluded = list(exclude_question_ids)
    seen_pools_broadest_last: list[list[Question]] = []

    for tier in deduped:
        remaining = count - len(selected)
        if remaining <= 0:
            break
        candidates = _candidates(
            db, standard=standard, subject=subject, chapter=tier["chapter"], topic=tier["topic"],
            difficulty=tier["difficulty"], exclude_question_ids=already_excluded,
        )
        unseen, seen_pool = _partition_seen(candidates, seen_question_ids)
        take = min(remaining, len(unseen))
        if take:
            picked = unseen if take == len(unseen) else random.sample(unseen, take)
            selected += picked
            already_excluded += [q.id for q in picked]
        seen_pools_broadest_last.append(seen_pool)

    remaining = count - len(selected)
    if remaining > 0:
        # Every tier's fresh supply is exhausted — repeat fallback, broadest
        # tier's seen pool preferred first (most likely to actually have
        # enough supply), never duplicating a question already picked above.
        already_picked_ids = {q.id for q in selected}
        combined_seen: list[Question] = []
        combined_ids: set[uuid.UUID] = set()
        for pool in reversed(seen_pools_broadest_last):
            for q in pool:
                if q.id not in combined_ids and q.id not in already_picked_ids:
                    combined_seen.append(q)
                    combined_ids.add(q.id)
        selected += _sample_preferring_unseen([], combined_seen, remaining, context=context)

    return selected


def select_adaptive_practice_questions(
    db: Session,
    student_id: uuid.UUID,
    standard: str,
    subject: str,
    count: int,
    seen_question_ids: set[uuid.UUID],
    chapter: str | None = None,
    *,
    engine_config: dict | None = None,
) -> tuple[list[Question], dict]:
    """"AI Recommended" Practice selection — the top-level orchestrator.
    Only reached from app/tests/service.py's generate_test when the
    caller specified a subject (optionally a chapter) but no topic and no
    difficulty_mix. `standard` is the caller's already-validated
    student.standard (Phase 9) — this function trusts it rather than
    re-fetching, since generate_test is the only real caller and already
    did that lookup.

    engine_config (ADMIN_PANEL_BUILD.md Phase 10): the admin-tunable
    override dict from app.adaptive_engine.service.get_active_config_values
    — omitted (the default, and every existing caller/test before Phase
    10), this behaves identically to the module's own hardcoded constants.

    Returns (selected_questions, debug_info); debug_info is persisted
    into Test.config["adaptive_selection"] by the caller so which
    strategy and pools actually ran is visible afterward — the same
    "personalization must be visible in what's persisted" principle
    Phase 8 already established, never applied silently.
    """
    cfg = engine_config or {}
    recent_window = cfg.get("recent_attempts_window", RECENT_ATTEMPTS_WINDOW)
    min_topic_confidence = cfg.get("min_attempts_for_topic_confidence", MIN_ATTEMPTS_FOR_TOPIC_CONFIDENCE)

    topics_by_name = _list_approved_topics(db, standard, subject, chapter)

    profiles = {
        topic: compute_topic_performance_profile(
            db, student_id, subject, topic, topic_chapter, seen_question_ids,
            recent_window=recent_window, min_topic_confidence=min_topic_confidence,
        )
        for topic, topic_chapter in topics_by_name.items()
    }

    pool_plan, strategy = allocate_practice_pools(
        count, profiles, topics_by_name,
        adaptive_weights=cfg.get("adaptive_pool_weights", ADAPTIVE_POOL_WEIGHTS),
        baseline_weights=cfg.get("baseline_pool_weights", BASELINE_POOL_WEIGHTS),
        weakness_weights=cfg.get("weakness_score_weights", WEAKNESS_SCORE_WEIGHTS),
        min_adaptive_subject=cfg.get("min_attempts_for_adaptive_subject", MIN_ATTEMPTS_FOR_ADAPTIVE_SUBJECT),
        max_weak_topics=cfg.get("max_weak_topics_per_set", MAX_WEAK_TOPICS_PER_SET),
        max_recent_mistake_topics=cfg.get("max_recent_mistake_topics", MAX_RECENT_MISTAKE_TOPICS),
        max_exploration_topics=cfg.get("max_exploration_topics", MAX_EXPLORATION_TOPICS),
        max_maintenance_topics=cfg.get("max_maintenance_topics", MAX_MAINTENANCE_TOPICS),
    )

    selected: list[Question] = []
    already_selected_ids: list[uuid.UUID] = []
    pool_debug: list[dict] = []

    for slice_ in pool_plan:
        if slice_["count"] <= 0:
            continue
        picked = _draw_with_fallback_expansion(
            db, standard=standard, subject=subject, chapter=slice_["chapter"], topic=slice_["topic"],
            difficulty=slice_["difficulty"], count=slice_["count"], exclude_question_ids=already_selected_ids,
            seen_question_ids=seen_question_ids,
            context=f"{slice_['pool']} pool ({slice_['topic']}, subject={subject!r})",
        )
        selected += picked
        already_selected_ids += [q.id for q in picked]
        pool_debug.append({"pool": slice_["pool"], "topic": slice_["topic"], "count": len(picked)})

    # Top up from a plain subject-wide draw if pool allocation under-filled
    # (a rounding edge, or every pool was genuinely empty for a subject
    # with no topic-tagged questions at all) — the caller always gets
    # exactly `count`, never silently fewer.
    if len(selected) < count:
        topup = _draw_with_fallback_expansion(
            db, standard=standard, subject=subject, chapter=chapter, topic=None, difficulty=None,
            count=count - len(selected), exclude_question_ids=already_selected_ids,
            seen_question_ids=seen_question_ids, context=f"top-up (subject={subject!r})",
        )
        selected += topup
        if topup:
            pool_debug.append({"pool": "topup", "topic": None, "count": len(topup)})

    return selected, {"strategy": strategy, "pools": pool_debug}
