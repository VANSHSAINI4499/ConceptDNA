"""Test generation ("intelligent selection", no AI call) and attempt lifecycle.

Phase 4 per Phases.md: Diagnostic/Practice/Mock generation + attempt capture,
ending in a raw score. finalize_attempt also triggers Phase 5's Learning
DNA recomputation (app/analytics/mastery.py) as a side effect of a
successful submit — see that call site's comment for why it's
synchronous rather than a queued job.
"""

import logging
import random
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import update
from sqlalchemy.orm import Session, selectinload

from app.analytics.mastery import recommend_difficulty_mix, recompute_topic_mastery_for_attempt
from app.auth.models import Profile
from app.questions.models import Option, Question
from app.tests.models import Attempt, AttemptAnswer, Test, TestQuestion
from app.tests.schemas import PracticeConfig

logger = logging.getLogger("tests")


class StudentStandardNotSetError(ValueError):
    """QUESTION-BANK-PIPELINE-PLAN.md Phase 9: a student's candidate pool
    is standard-partitioned now — Question.standard == student.standard is
    a required filter, not optional. profiles.standard is nullable
    (Phase 3) for a real reason (1,811 existing questions and every
    existing student had no value until the Phase 9 backfill), but
    generating a test for a student who still has none must fail loudly
    with a clear, actionable message — never silently return zero
    candidates with no explanation, which is exactly the bug this
    exception exists to prevent. Subclasses ValueError so the existing
    generic `except ValueError` handlers in tests/router.py and
    milestones/router.py already turn this into a clear 400 with no router
    changes needed.
    """

    def __init__(self, student_id: uuid.UUID):
        super().__init__(
            f"Student {student_id} has no standard set (11th/12th/dropper) — "
            "cannot generate a standard-partitioned test until their profile is complete."
        )


def _require_student_standard(db: Session, student_id: uuid.UUID) -> str:
    student = db.get(Profile, student_id)
    if student is None or student.standard is None:
        raise StudentStandardNotSetError(student_id)
    return student.standard

SUBJECTS = ("Physics", "Chemistry", "Botany", "Zoology")

DEFAULT_MARKING_SCHEME = {"correct": 4, "wrong": -1, "unattempted": 0}

# Fixed presets — no student input needed for diagnostic/mock. Not specified
# numerically anywhere in PRD.md/Architecture.md; these are a documented,
# easily-changed default, not a hard requirement.
DIAGNOSTIC_QUESTIONS_PER_SUBJECT = 10  # 40 total, broad coverage across all four subjects
DIAGNOSTIC_DIFFICULTY_MIX = {"easy": 0.4, "medium": 0.4, "hard": 0.2}
# 45 per subject / 180 total, matches PRD.md's explicit NEET mock format.
MOCK_QUESTIONS_PER_SUBJECT = 45

# Phase 7 (Phase-Prompts.md): real NEET pacing is 200 minutes for 180
# questions. Applied uniformly to every test type (diagnostic/practice/mock)
# rather than inventing a separate arbitrary duration per type — this is
# the same ratio DashboardView.tsx's copy already quotes for Mock ("180
# Questions • 200 Minutes"), just generalized to any question count.
NEET_SECONDS_PER_QUESTION = 200 * 60 / 180  # ≈ 66.67s/question


def _duration_seconds(question_count: int, db: Session | None = None) -> int:
    """Uses the admin-configurable override (app/platform_settings) when a
    db session is given and one is actually set — otherwise the real NEET
    pace constant above, completely unchanged from before Phase 12."""
    seconds_per_question = NEET_SECONDS_PER_QUESTION
    if db is not None:
        from app.platform_settings.service import get_or_create_settings

        override = get_or_create_settings(db).default_test_seconds_per_question
        if override:
            seconds_per_question = override
    return round(question_count * seconds_per_question)


class InsufficientQuestionsError(Exception):
    """Raised instead of silently returning fewer questions than requested —
    matches this project's established "honest failure over a silent gap"
    pattern (see app/ai_pipeline/extractor.py's ExtractionQualityError)."""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _bucket_counts(total: int, mix: dict[str, float]) -> dict[str, int]:
    """Splits `total` across difficulty buckets by fraction, reconciling
    rounding so the buckets sum to exactly `total` rather than silently
    landing a question or two short."""
    raw = {d: total * frac for d, frac in mix.items()}
    counts = {d: int(v) for d, v in raw.items()}
    remainder = total - sum(counts.values())
    if remainder > 0:
        order = sorted(raw, key=lambda d: raw[d] - counts[d], reverse=True)
        for d in order[:remainder]:
            counts[d] += 1
    return counts


def _candidates(
    db: Session,
    *,
    standard: str,
    subject: str,
    chapter: str | None,
    topic: str | None,
    difficulty: str | None,
    exclude_question_ids: list[uuid.UUID] | None = None,
) -> list[Question]:
    """A Student may only ever be served `approved` questions (Rules.md) —
    the one hard filter every branch of generate_test goes through.
    `standard` is the other hard filter (Phase 9, QUESTION-BANK-PIPELINE-
    PLAN.md) — a required kwarg, not optional, so a future call site can't
    silently forget it and reintroduce the empty-pool bug this phase exists
    to fix.

    `exclude_question_ids` is a narrow, explicit exclusion list (e.g.
    "Practice Similar" excluding the bookmarked question it was launched
    from — phases_of_question.md Phase 3) — not the general "never repeat
    anything already seen" policy, which is a separate, later concern
    (Phase 7) applied by default rather than opted into per-request.
    """
    query = db.query(Question).filter(
        Question.status == "approved",
        Question.is_retired.is_(False),
        Question.standard == standard,
        Question.subject == subject,
    )
    if chapter:
        query = query.filter(Question.chapter == chapter)
    if topic:
        query = query.filter(Question.topic == topic)
    if difficulty:
        query = query.filter(Question.difficulty == difficulty)
    if exclude_question_ids:
        query = query.filter(Question.id.notin_(exclude_question_ids))
    return query.all()


def _seen_question_ids(db: Session, student_id: uuid.UUID) -> set[uuid.UUID]:
    """Every question ID that has ever appeared in a generated test for
    this student — across every test type, and regardless of whether the
    student ever answered it or even submitted that test (Phase 7,
    phases_of_question.md): being shown a question's stem is "exposure,"
    not just answering it. A live read over TestQuestion/Test — the same
    rows every test-generation path already writes — never a separate
    ledger that could drift out of sync.
    """
    rows = (
        db.query(TestQuestion.question_id)
        .join(Test, Test.id == TestQuestion.test_id)
        .filter(Test.student_id == student_id)
        .all()
    )
    return {r[0] for r in rows}


def _partition_seen(
    candidates: list[Question], seen_question_ids: set[uuid.UUID]
) -> tuple[list[Question], list[Question]]:
    unseen = [q for q in candidates if q.id not in seen_question_ids]
    seen = [q for q in candidates if q.id in seen_question_ids]
    return unseen, seen


def _sample_preferring_unseen(
    unseen: list[Question], seen: list[Question], count: int, *, context: str
) -> list[Question]:
    """Draws `count` questions, preferring not-yet-seen ones and only
    reaching into `seen` (already-exposed questions) to cover a shortfall
    — a repeat is an honest, logged fallback here, never a silent default
    (Phase 7, phases_of_question.md: "exclude already-seen questions from
    new selections by default," not "never show a repeat under any
    circumstance" — the existing product would otherwise start hard-failing
    test generation the moment a student's practice history exhausts a
    narrow topic's supply, which is a worse outcome than an occasional,
    visible repeat).
    """
    if len(unseen) >= count:
        return random.sample(unseen, count)

    shortfall = count - len(unseen)
    if len(seen) < shortfall:
        raise InsufficientQuestionsError(
            f"Need {count} approved question(s) for {context}, only {len(unseen) + len(seen)} "
            f"available even allowing repeats of previously-seen questions."
        )
    logger.info(
        "Question pool exhausted for %s — reusing %d previously-seen question(s) to fill "
        "%d requested (%d fresh, %d repeat).",
        context, shortfall, count, len(unseen), shortfall,
    )
    return unseen + random.sample(seen, shortfall)


def _select_questions(
    db: Session,
    *,
    standard: str,
    subject: str,
    chapter: str | None,
    topic: str | None,
    difficulty: str | None,
    count: int,
    exclude_question_ids: list[uuid.UUID] | None = None,
    seen_question_ids: set[uuid.UUID] | None = None,
) -> list[Question]:
    """Exact-count selection — used by practice/mock, where a difficulty
    shortfall is a real, user-facing failure (the student explicitly
    configured that mix, or the whole-subject mock pool is just short).
    Diagnostic uses _allocate_with_fallback below instead, precisely
    because it's a fixed system default the student never chose.

    `exclude_question_ids` (hard, e.g. Phase 3's "Practice Similar"
    avoiding the bookmarked question) is applied first, unconditionally.
    `seen_question_ids` (soft — Phase 7's default exposure avoidance) is
    then applied preferentially on top of whatever that leaves — see
    _sample_preferring_unseen.
    """
    candidates = _candidates(
        db, standard=standard, subject=subject, chapter=chapter, topic=topic, difficulty=difficulty,
        exclude_question_ids=exclude_question_ids,
    )
    if len(candidates) < count:
        raise InsufficientQuestionsError(
            f"Need {count} approved question(s) for standard={standard!r} subject={subject!r} "
            f"chapter={chapter!r} topic={topic!r} difficulty={difficulty!r}, only {len(candidates)} "
            f"available (after exclusions)."
        )
    if not seen_question_ids:
        return random.sample(candidates, count)

    unseen, seen = _partition_seen(candidates, seen_question_ids)
    context = f"standard={standard!r} subject={subject!r} chapter={chapter!r} topic={topic!r} difficulty={difficulty!r}"
    return _sample_preferring_unseen(unseen, seen, count, context=context)


def _normalize_weights(weights: dict[str, float]) -> dict[str, float]:
    total_weight = sum(weights.values())
    if total_weight <= 0:
        return {}
    return {d: w / total_weight for d, w in weights.items()}


def _allocate_counts_with_fallback(total: int, mix: dict[str, float], available: dict[str, int]) -> dict[str, int]:
    """Pure allocation math (no DB, no Question objects — fully unit
    testable on its own): splits `total` across `mix`'s difficulty buckets
    as close to the configured proportions as possible, but a bucket short
    on `available` supply never fails the whole allocation — its shortfall
    is redistributed, round by round, to the other buckets that still have
    spare capacity, weighted by their own share of `mix` (re-normalized
    each round as buckets get exhausted). Reuses _bucket_counts's
    largest-remainder rounding each round, which is also what makes a
    single-unit shortfall land on the highest-weighted remaining bucket
    rather than splitting fractionally.

    Returns counts that sum to `total` whenever
    sum(available.values()) >= total; otherwise sums to whatever the
    subject's total real supply is, and the caller decides whether that's
    a real failure.
    """
    allocated = {d: 0 for d in mix}
    remaining_weights = dict(mix)
    remaining_total = total

    while remaining_total > 0 and remaining_weights:
        proposed = _bucket_counts(remaining_total, _normalize_weights(remaining_weights))
        progress = False
        for difficulty in list(remaining_weights):
            want = proposed.get(difficulty, 0)
            if want == 0:
                continue
            capacity = available.get(difficulty, 0) - allocated[difficulty]
            take = min(want, capacity)
            if take > 0:
                allocated[difficulty] += take
                remaining_total -= take
                progress = True
            if capacity - take <= 0:
                remaining_weights.pop(difficulty, None)
        if not progress:
            break  # every remaining bucket is fully exhausted — can't fill more

    return allocated


def _allocate_with_fallback(
    db: Session, *, standard: str, subject: str, mix: dict[str, float], total: int,
    seen_question_ids: set[uuid.UUID] | None = None,
) -> list[Question]:
    """Diagnostic-only entry point: fills `total` approved questions for
    `subject`, preferring `mix`'s difficulty proportions but gracefully
    falling back (see _allocate_counts_with_fallback) instead of raising
    just because one difficulty bucket is thin. Only raises when the
    subject's approved supply across ALL difficulties combined is still
    short of `total` — that's a real, unrecoverable shortage.

    The difficulty-allocation math below always sizes against the FULL
    supply per bucket (seen + unseen) — that's the real ceiling on what
    can be filled at all. `seen_question_ids` only affects which
    questions are actually drawn once `n` is decided per bucket (Phase 7:
    prefer unseen, fall back to repeats — see _sample_preferring_unseen).
    """
    available_questions = {
        difficulty: _candidates(db, standard=standard, subject=subject, chapter=None, topic=None, difficulty=difficulty)
        for difficulty in mix
    }
    counts = _allocate_counts_with_fallback(total, mix, {d: len(qs) for d, qs in available_questions.items()})

    total_allocated = sum(counts.values())
    if total_allocated < total:
        raise InsufficientQuestionsError(
            f"Need {total} approved question(s) for standard={standard!r} subject={subject!r}, only "
            f"{total_allocated} available across all difficulty levels."
        )

    selected: list[Question] = []
    for difficulty, n in counts.items():
        if not n:
            continue
        if seen_question_ids:
            unseen, seen = _partition_seen(available_questions[difficulty], seen_question_ids)
            selected += _sample_preferring_unseen(
                unseen, seen, n, context=f"subject={subject!r} difficulty={difficulty!r} (diagnostic)"
            )
        else:
            selected += random.sample(available_questions[difficulty], n)
    return selected


def generate_test(
    db: Session, student_id: uuid.UUID, test_type: str, config: PracticeConfig | None
) -> Test:
    # Phase 9 (QUESTION-BANK-PIPELINE-PLAN.md): every candidate query below
    # is standard-partitioned — fetched and validated once, here, rather
    # than trusted from each individual call site, so a future caller can't
    # forget it and silently reintroduce an empty candidate pool.
    standard = _require_student_standard(db, student_id)

    # Phase 7 (phases_of_question.md): by default, a question already
    # shown to this student — in any past test, any test type, answered
    # or not — is avoided in a new selection, falling back to a repeat
    # only when the fresh supply genuinely can't fill the request (see
    # _sample_preferring_unseen). One query, computed once per generation
    # call, reused across every subject/difficulty bucket below.
    seen_question_ids = _seen_question_ids(db, student_id)

    if test_type == "practice":
        if config is None:
            raise ValueError("practice tests require a config")

        adaptive_debug: dict | None = None
        difficulty_mix: dict[str, float] | None

        if config.topic is None and config.difficulty_mix is None:
            # "AI Recommended" (phases_of_question.md addendum, approved
            # 2026-08-28): no topic and no difficulty_mix pinned at all —
            # the adaptive multi-topic engine decides everything (which
            # topics, how many questions each, what difficulty within
            # them) from this student's real performance history. See
            # app/analytics/adaptive_practice.py. Deferred import: that
            # module imports several of THIS module's own helpers
            # (_candidates, _sample_preferring_unseen, etc. — reused, not
            # duplicated) which would otherwise be a circular import at
            # module load time; by the time generate_test actually runs,
            # both modules are already fully loaded, so this is safe.
            from app.adaptive_engine.service import get_active_config_values
            from app.analytics.adaptive_practice import select_adaptive_practice_questions

            selected, adaptive_debug = select_adaptive_practice_questions(
                db, student_id, standard, config.subject, config.count, seen_question_ids, chapter=config.chapter,
                engine_config=get_active_config_values(db),
            )
            difficulty_mix = None
        else:
            # A caller that already knows what mix it wants (the manual
            # config form's explicit sliders, Recovery Engine's own
            # inventory-aware single-bucket mix, Bookmarks' "Practice
            # Similar") keeps deciding for itself — this only fills one in
            # when it wasn't given, from this student's real TopicMastery
            # for the chosen scope (Phase 8), never a fixed default
            # sequence.
            difficulty_mix = config.difficulty_mix or recommend_difficulty_mix(
                db, student_id, config.subject, config.topic
            )
            counts = _bucket_counts(config.count, difficulty_mix)
            try:
                exclude_question_ids = (
                    [uuid.UUID(qid) for qid in config.exclude_question_ids] if config.exclude_question_ids else None
                )
            except ValueError as exc:
                raise ValueError(f"Invalid exclude_question_ids: {exc}") from exc
            selected = []
            for difficulty, n in counts.items():
                if n == 0:
                    continue
                selected += _select_questions(
                    db, standard=standard, subject=config.subject, chapter=config.chapter, topic=config.topic,
                    difficulty=difficulty, count=n, exclude_question_ids=exclude_question_ids,
                    seen_question_ids=seen_question_ids,
                )

        test_config = {
            "subject": config.subject,
            "chapter": config.chapter,
            "topic": config.topic,
            "count": config.count,
            # The mix actually used, not necessarily what the client sent
            # — real personalization must be visible in what's persisted,
            # not silently applied and then hidden behind the original
            # request shape. None for the adaptive multi-topic path, which
            # has no single mix — see adaptive_selection instead.
            "difficulty_mix": difficulty_mix,
            "marking_scheme": DEFAULT_MARKING_SCHEME,
            "duration_seconds": _duration_seconds(len(selected), db),
        }
        if adaptive_debug is not None:
            test_config["adaptive_selection"] = adaptive_debug

    elif test_type == "diagnostic":
        selected = []
        for subject in SUBJECTS:
            selected += _allocate_with_fallback(
                db, standard=standard, subject=subject, mix=DIAGNOSTIC_DIFFICULTY_MIX,
                total=DIAGNOSTIC_QUESTIONS_PER_SUBJECT, seen_question_ids=seen_question_ids,
            )
        test_config = {
            "questions_per_subject": DIAGNOSTIC_QUESTIONS_PER_SUBJECT,
            "difficulty_mix": DIAGNOSTIC_DIFFICULTY_MIX,
            "marking_scheme": DEFAULT_MARKING_SCHEME,
            "duration_seconds": _duration_seconds(len(selected), db),
        }

    elif test_type == "mock":
        # Real NEET mocks aren't difficulty-curated by the student — natural
        # distribution within each subject, not bucketed.
        selected = []
        for subject in SUBJECTS:
            selected += _select_questions(
                db, standard=standard, subject=subject, chapter=None, topic=None, difficulty=None,
                count=MOCK_QUESTIONS_PER_SUBJECT, seen_question_ids=seen_question_ids,
            )
        test_config = {
            "questions_per_subject": MOCK_QUESTIONS_PER_SUBJECT,
            "marking_scheme": DEFAULT_MARKING_SCHEME,
            "duration_seconds": _duration_seconds(len(selected), db),
        }

    else:
        raise ValueError(f"Unknown test_type: {test_type}")

    return _persist_generated_test(db, student_id, test_type, selected, test_config)


def _persist_generated_test(
    db: Session, student_id: uuid.UUID, test_type: str, selected: list[Question], test_config: dict
) -> Test:
    """Shared tail for every test-generation path (practice/diagnostic/mock
    above, and generate_milestone_test below) — one place that actually
    writes the Test + TestQuestion rows, so a new test type never
    reimplements this and risks drifting from it."""
    random.shuffle(selected)

    test = Test(test_type=test_type, student_id=student_id, config=test_config)
    db.add(test)
    db.flush()
    for i, q in enumerate(selected):
        db.add(TestQuestion(test_id=test.id, question_id=q.id, order_index=i))
    db.commit()
    db.refresh(test)
    return test


def generate_milestone_test(db: Session, student_id: uuid.UUID, milestone_config) -> Test:
    """Official Milestone Test generation (Phase 4, phases_of_question.md):
    the same natural, uncurated per-subject distribution as `mock` above,
    sized to milestone_config.question_count (180 by default — real NEET
    format, 45/subject). Never reachable through generate_test/POST /tests
    — a test_type of "milestone" there is rejected as "Unknown test_type"
    (see the else-branch above). This is only ever called from
    app/milestones/service.py, and only after that module has already
    confirmed server-side that this specific milestone is unlocked for
    this student — this function itself does not re-check eligibility.
    """
    standard = _require_student_standard(db, student_id)
    seen_question_ids = _seen_question_ids(db, student_id)
    per_subject = milestone_config.question_count // len(SUBJECTS)
    selected: list[Question] = []
    for subject in SUBJECTS:
        selected += _select_questions(
            db, standard=standard, subject=subject, chapter=None, topic=None, difficulty=None,
            count=per_subject, seen_question_ids=seen_question_ids,
        )
    test_config = {
        "milestone_config_id": str(milestone_config.id),
        "sequence_order": milestone_config.sequence_order,
        "questions_per_subject": per_subject,
        "marking_scheme": DEFAULT_MARKING_SCHEME,
        "duration_seconds": _duration_seconds(len(selected), db),
    }
    return _persist_generated_test(db, student_id, "milestone", selected, test_config)


def start_attempt(db: Session, test: Test) -> Attempt:
    """Idempotent: returns the existing in_progress Attempt rather than
    creating a duplicate if the student re-opens a test they already began."""
    existing = db.query(Attempt).filter_by(test_id=test.id, status="in_progress").first()
    if existing is not None:
        return existing

    attempt = Attempt(test_id=test.id, student_id=test.student_id)
    db.add(attempt)
    if test.started_at is None:
        test.started_at = _now()
    db.commit()
    db.refresh(attempt)
    return attempt


def attempt_expires_at(attempt: Attempt) -> datetime | None:
    """None for a test generated before Phase 7 (no duration_seconds in its
    config) — those stay untimed rather than being retroactively cut off;
    every test generated from here on always has one (see generate_test)."""
    duration = (attempt.test.config or {}).get("duration_seconds")
    if duration is None:
        return None
    return attempt.started_at + timedelta(seconds=duration)


def attempt_remaining_seconds(attempt: Attempt) -> int | None:
    """Always computed fresh from the server's own clock — never cached,
    never trusts anything the client sent. This is the one number the
    frontend timer is allowed to treat as truth (Phase-Prompts.md's Phase 7:
    "do not rely on setInterval() ... the backend must be the authority")."""
    expires_at = attempt_expires_at(attempt)
    if expires_at is None:
        return None
    return max(0, int((expires_at - _now()).total_seconds()))


class AttemptExpiredError(Exception):
    """Raised by submit_answer once attempt_remaining_seconds hits 0 — the
    one enforcement point that actually matters: a client can display
    whatever countdown it wants, but no new answer can be recorded past the
    real, server-computed deadline. Submitting the attempt itself
    (finalize_attempt) is deliberately NOT gated this way — see that
    function's own docstring for why."""


def submit_answer(
    db: Session,
    attempt: Attempt,
    question_id: uuid.UUID,
    selected_option_id: uuid.UUID | None,
    time_spent_seconds: int | None,
) -> AttemptAnswer:
    """Upserts one question's answer. `is_correct` is always computed here,
    server-side, from the option actually selected — never accepted from the
    client (Rules.md: server is the source of truth for scoring)."""
    remaining = attempt_remaining_seconds(attempt)
    if remaining is not None and remaining <= 0:
        raise AttemptExpiredError("Time is up for this test.")

    is_correct = None
    if selected_option_id is not None:
        option = db.get(Option, selected_option_id)
        if option is None or option.question_id != question_id:
            raise ValueError("selected_option_id does not belong to question_id")
        is_correct = option.is_correct

    answer = db.query(AttemptAnswer).filter_by(attempt_id=attempt.id, question_id=question_id).first()
    if answer is None:
        answer = AttemptAnswer(attempt_id=attempt.id, question_id=question_id)
        db.add(answer)

    answer.selected_option_id = selected_option_id
    answer.is_correct = is_correct
    answer.time_spent_seconds = time_spent_seconds
    answer.answered_at = _now()
    db.commit()
    db.refresh(answer)
    return answer


def _build_attempt_report(
    db: Session,
    attempt: Attempt,
    test: Test,
    answers_by_question: dict[uuid.UUID, AttemptAnswer],
    marking_scheme: dict,
    correct: int,
    wrong: int,
    unattempted: int,
    score: float,
    submitted_at: datetime,
) -> dict:
    """Phase 8 (Phase-Prompts.md): the full per-attempt performance report —
    question-wise, subject-wise, and difficulty-wise breakdown, plus the
    same total/correct/wrong/unattempted/score/accuracy/time-taken fields
    already on the attempt. Called once, from inside finalize_attempt's own
    race-safe conditional UPDATE, so this is generated and persisted
    exactly once per attempt, same guarantee as the score itself.
    """
    tqs = sorted(test.questions, key=lambda tq: tq.order_index)
    questions_by_id = {
        q.id: q for q in db.query(Question).filter(Question.id.in_([tq.question_id for tq in tqs])).all()
    }

    subject_stats: dict[str, dict] = {}
    difficulty_stats: dict[str, dict] = {}
    question_breakdown = []

    for tq in tqs:
        q = questions_by_id.get(tq.question_id)
        subject = q.subject if q else "Unknown"
        difficulty = q.difficulty if q else "unknown"
        answer = answers_by_question.get(tq.question_id)
        is_correct = answer.is_correct if answer and answer.selected_option_id is not None else None

        for stats, bucket_key in ((subject_stats, subject), (difficulty_stats, difficulty)):
            bucket = stats.setdefault(bucket_key, {"total": 0, "correct": 0, "wrong": 0, "unattempted": 0})
            bucket["total"] += 1
            if is_correct is None:
                bucket["unattempted"] += 1
            elif is_correct:
                bucket["correct"] += 1
            else:
                bucket["wrong"] += 1

        question_breakdown.append(
            {
                "question_id": str(tq.question_id),
                "order_index": tq.order_index,
                "subject": subject,
                "difficulty": difficulty,
                "is_correct": is_correct,
                "time_spent_seconds": answer.time_spent_seconds if answer else None,
            }
        )

    def _finalize_buckets(stats: dict[str, dict], key_name: str) -> list[dict]:
        result = []
        for key, s in stats.items():
            attempted = s["correct"] + s["wrong"]
            accuracy = round(s["correct"] / attempted * 100, 1) if attempted else None
            result.append({key_name: key, **s, "accuracy_percentage": accuracy})
        return result

    total_questions = len(tqs)
    attempted_count = correct + wrong
    accuracy_percentage = round(correct / attempted_count * 100, 1) if attempted_count else 0.0
    # Wall-clock duration, not summed per-question time_spent_seconds — the
    # latter has gaps whenever a question was left idle without ever being
    # answered, which would understate how long the attempt actually took.
    # Capped at the test's own duration_seconds (when timed — Phase 7):
    # finalize_attempt deliberately never rejects a late submit (a flaky
    # network can retry it minutes after the real deadline — see that
    # function's docstring), so raw wall-clock time here could otherwise
    # read as "took 46 minutes" for a 20-minute test purely from submit-call
    # lag, not from any extra time actually spent answering.
    raw_time_taken = max(0, int((submitted_at - attempt.started_at).total_seconds()))
    duration_seconds = (test.config or {}).get("duration_seconds")
    time_taken_seconds = min(raw_time_taken, duration_seconds) if duration_seconds is not None else raw_time_taken

    return {
        "total_questions": total_questions,
        "correct_count": correct,
        "wrong_count": wrong,
        "unattempted_count": unattempted,
        "score": score,
        "max_possible_score": total_questions * marking_scheme.get("correct", 4),
        "accuracy_percentage": accuracy_percentage,
        "time_taken_seconds": time_taken_seconds,
        "subject_breakdown": _finalize_buckets(subject_stats, "subject"),
        "difficulty_breakdown": _finalize_buckets(difficulty_stats, "difficulty"),
        "question_breakdown": question_breakdown,
        "generated_at": submitted_at.isoformat(),
    }


def finalize_attempt(db: Session, attempt: Attempt) -> dict:
    """Marks the attempt (and its test) submitted, computes the raw score
    from the test's own marking-scheme snapshot (never the current default
    — a later scheme change must never retroactively change an
    already-taken test's meaning), and persists the full performance
    report (_build_attempt_report) in the same atomic write.

    Deliberately NOT gated on attempt_remaining_seconds, unlike
    submit_answer — this is exactly the call the frontend's own
    auto-submit-at-zero makes, so rejecting it for arriving "late" would
    reject the very mechanism meant to fire once time is up. It's also
    the call a flaky network retries, possibly minutes after expiry;
    rejecting it would strand a real submission. Scoring only ever
    reflects answers submit_answer actually accepted before the deadline
    (submit_answer's own gate), so a submit arriving late can't include any
    work done after time was up — there's nothing to protect against here.

    Phase 7 (Phase-Prompts.md): "a submission request arriving after
    expiration is rejected/handled correctly server-side" is satisfied by
    submit_answer's gate, not this one — see its docstring.

    The actual state transition is a single conditional UPDATE (`WHERE
    status = 'in_progress'`), not a read-then-write — the caller (router)
    already checks `attempt.status` before calling this, but that check and
    this write are two separate DB round-trips, so two near-simultaneous
    submit requests (double-click, retry-after-timeout) can both pass the
    check before either commits. Verified live: two concurrent POSTs to
    /submit both returned 200 pre-fix. Harmless today only because scoring
    is a pure function of already-persisted answers, but that stops being
    true the moment any side effect (Learning DNA, notifications) gets
    hung off this path. The conditional UPDATE makes exactly one request
    the real writer; the loser detects `rowcount == 0` and returns the
    identical, already-computed result instead of writing again."""
    test = attempt.test
    marking_scheme = (test.config or {}).get("marking_scheme", DEFAULT_MARKING_SCHEME)
    answers_by_question = {a.question_id: a for a in attempt.answers}

    correct = wrong = unattempted = 0
    score = 0.0
    for tq in test.questions:
        answer = answers_by_question.get(tq.question_id)
        if answer is None or answer.selected_option_id is None:
            unattempted += 1
            score += marking_scheme.get("unattempted", 0)
        elif answer.is_correct:
            correct += 1
            score += marking_scheme.get("correct", 4)
        else:
            wrong += 1
            score += marking_scheme.get("wrong", -1)

    submitted_at = _now()
    report = _build_attempt_report(
        db, attempt, test, answers_by_question, marking_scheme, correct, wrong, unattempted, score, submitted_at
    )
    outcome = db.execute(
        update(Attempt)
        .where(Attempt.id == attempt.id, Attempt.status == "in_progress")
        .values(status="submitted", submitted_at=submitted_at, score=score, report=report)
    )
    if outcome.rowcount == 1:
        test.status = "submitted"
        test.submitted_at = submitted_at
    # else: another concurrent request already won the race and committed
    # this exact same (deterministic) result — nothing left to write.
    db.commit()

    if outcome.rowcount == 1:
        # Synchronous, not a queued Celery job (Rules.md names this as a
        # candidate) — scoring above is already synchronous despite Rules.md
        # naming it too, and per-attempt mastery recompute is bounded work
        # (one test's worth of topics), so matching that existing precedent
        # beats adding a new async job type for this pass. Rules.md's other
        # line — never fail a submission because this step errors — is why
        # this is try/except'd: the score above is already committed and
        # correct regardless of what happens here.
        try:
            recompute_topic_mastery_for_attempt(db, attempt)
        except Exception:
            logger.exception("Learning DNA recompute failed for attempt %s", attempt.id)

    total_questions = len(test.questions)
    return {
        "attempt_id": str(attempt.id),
        "score": score,
        "max_possible_score": total_questions * marking_scheme.get("correct", 4),
        "total_questions": total_questions,
        "correct_count": correct,
        "wrong_count": wrong,
        "unattempted_count": unattempted,
    }


def list_student_mistakes(db: Session, student_id: uuid.UUID) -> list[tuple[AttemptAnswer, int]]:
    """Every question `student_id` has answered incorrectly across their own
    submitted attempts — the Mistake Book's data source.

    Deliberately not a separate `mistakes` table kept in sync via inserts at
    submit time: `AttemptAnswer.is_correct` already records exactly this,
    set once in submit_answer and never touched again, and the existing
    Test Performance Report already proves it's populated correctly. A
    second table would just be a second place for the same fact to go
    stale. This is a read query over that existing data instead.

    `is_correct.is_(False)` (not `is_correct != True`) deliberately excludes
    unattempted questions, whose `is_correct` is NULL — same "attempted and
    wrong" semantics finalize_attempt itself uses to count `wrong`.

    The same question missed on more than one attempt collapses to a single
    entry (the most recent miss) rather than one row per occurrence — see
    the returned `times_wrong` count for how many times it happened.
    Filtered strictly by `student_id` (the authenticated Profile.id, the
    same identity every other /tests and /attempts route already filters
    by) — one student can never see another's mistakes.
    """
    rows = (
        db.query(AttemptAnswer)
        .join(Attempt, AttemptAnswer.attempt_id == Attempt.id)
        .filter(
            Attempt.student_id == student_id,
            Attempt.status == "submitted",
            AttemptAnswer.is_correct.is_(False),
        )
        .options(selectinload(AttemptAnswer.attempt))
        .order_by(AttemptAnswer.answered_at.desc())
        .all()
    )

    latest_by_question: dict[uuid.UUID, AttemptAnswer] = {}
    counts: dict[uuid.UUID, int] = {}
    for row in rows:
        counts[row.question_id] = counts.get(row.question_id, 0) + 1
        latest_by_question.setdefault(row.question_id, row)  # rows are newest-first

    return [(row, counts[row.question_id]) for row in latest_by_question.values()]
