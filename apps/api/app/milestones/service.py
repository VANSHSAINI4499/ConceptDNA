import uuid

from sqlalchemy.orm import Session, selectinload

from app.milestones.models import MilestoneConfig
from app.milestones.schemas import MilestoneProgressItem, MilestoneProgressResponse
from app.tests.models import Attempt, Test
from app.tests.service import DEFAULT_MARKING_SCHEME


def list_milestone_configs(db: Session) -> list[MilestoneConfig]:
    return db.query(MilestoneConfig).filter_by(is_active=True).order_by(MilestoneConfig.sequence_order).all()


def get_milestone_config(db: Session, sequence_order: int) -> MilestoneConfig | None:
    return db.query(MilestoneConfig).filter_by(sequence_order=sequence_order, is_active=True).one_or_none()


def compute_milestone_progress(db: Session, student_id: uuid.UUID) -> MilestoneProgressResponse:
    """Sequential unlock, computed fresh from real Test/Attempt rows every
    call — never a separately stored "unlocked" flag that could drift
    from what the student actually did (same principle as
    app/analytics/service.py's compute_student_analytics).

    Milestone 1 is always available. Milestone N+1 is available only once
    milestone N has at least one submitted attempt scoring >=
    milestone_configs.pass_threshold — enforced here, the one place both
    this read and the write-gate in start_milestone_test (router.py) go
    through, so they can never disagree.
    """
    configs = list_milestone_configs(db)

    # One query for every milestone test this student has ever generated,
    # not one query per milestone — cheap regardless of how many
    # milestones exist. Each Test's config carries which milestone it
    # belongs to (Test.config["milestone_config_id"] — see
    # app/tests/service.py's generate_milestone_test), the same
    # JSONB-config convention practice's `subject`/`topic` already use.
    tests = (
        db.query(Test)
        .options(selectinload(Test.attempts))
        .filter(Test.student_id == student_id, Test.test_type == "milestone")
        .all()
    )

    # config_id (str) -> list of (submitted Attempt, its Test's id)
    attempts_by_config_id: dict[str, list[tuple[Attempt, uuid.UUID]]] = {}
    for test in tests:
        config_id = (test.config or {}).get("milestone_config_id")
        if not config_id:
            continue
        for attempt in test.attempts:
            if attempt.status == "submitted" and attempt.score is not None:
                attempts_by_config_id.setdefault(config_id, []).append((attempt, test.id))

    items: list[MilestoneProgressItem] = []
    current_sequence_order: int | None = None
    predecessor_cleared = True  # milestone 1 has no predecessor to require

    correct_points = DEFAULT_MARKING_SCHEME.get("correct", 4)

    for config in configs:
        attempts_with_test = attempts_by_config_id.get(str(config.id), [])
        clearing = [(a, tid) for a, tid in attempts_with_test if float(a.score) >= config.pass_threshold]

        if not predecessor_cleared:
            status = "locked"
        elif clearing:
            status = "cleared"
        elif attempts_with_test:
            status = "not_cleared"
        else:
            status = "available"

        if current_sequence_order is None and status in ("available", "not_cleared"):
            current_sequence_order = config.sequence_order

        best_score = max((float(a.score) for a, _ in attempts_with_test), default=None)
        completed_at = min((a.submitted_at for a, _ in clearing), default=None)
        best_attempt_test_id = None
        if attempts_with_test:
            best_attempt, best_test_id = max(attempts_with_test, key=lambda pair: float(pair[0].score))
            best_attempt_test_id = str(best_test_id)

        items.append(
            MilestoneProgressItem(
                sequence_order=config.sequence_order,
                name=config.name,
                status=status,
                total_marks=config.question_count * correct_points,
                pass_threshold=config.pass_threshold,
                best_score=best_score,
                attempts=len(attempts_with_test),
                completed_at=completed_at,
                best_attempt_test_id=best_attempt_test_id,
            )
        )
        predecessor_cleared = status == "cleared"

    return MilestoneProgressResponse(items=items, current_sequence_order=current_sequence_order)


class MilestoneLockedError(Exception):
    """Raised when a student attempts to start a milestone that isn't
    unlocked for them yet — the one real server-side enforcement point
    (app/milestones/router.py's start_milestone_test). A request naming
    any sequence_order at all, not just an adjacent one, goes through
    this same check."""


def is_milestone_unlocked(db: Session, student_id: uuid.UUID, sequence_order: int) -> bool:
    progress = compute_milestone_progress(db, student_id)
    item = next((p for p in progress.items if p.sequence_order == sequence_order), None)
    return item is not None and item.status in ("available", "not_cleared")
