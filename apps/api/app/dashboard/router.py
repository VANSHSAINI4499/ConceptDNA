from collections import defaultdict
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.analytics.models import TopicMastery
from app.auth.models import Profile
from app.core.db import get_db
from app.core.security import require_admin
from app.dashboard.schemas import (
    DailyCount,
    DashboardSummary,
    PlatformAnalytics,
    PlatformFunnel,
    SubjectPerformance,
    WeakestTopicItem,
)
from app.questions.models import Question
from app.students.models import Batch
from app.tests.models import Attempt, AttemptAnswer

router = APIRouter(prefix="/admin", tags=["dashboard"])

# Below this many total answers across all students, a topic's average
# mastery is too noisy to call "weak" with any confidence — excluded
# rather than shown with a misleadingly precise-looking number.
MIN_TOPIC_SAMPLE = 5


@router.get("/dashboard/summary", response_model=DashboardSummary)
def get_dashboard_summary(
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> DashboardSummary:
    active_students = db.query(Profile).filter(Profile.role == "student", Profile.is_active.is_(True)).count()

    seven_days_ago = datetime.now(timezone.utc) - timedelta(days=7)
    new_enrollments_7d = (
        db.query(Profile)
        .filter(Profile.role == "student", Profile.plan_status == "active", Profile.plan_started_at >= seven_days_ago)
        .count()
    )

    total_batches = db.query(Batch).count()
    active_batches = db.query(Batch).filter(Batch.is_active.is_(True)).count()

    rows = (
        db.query(
            TopicMastery.subject, TopicMastery.topic,
            func.avg(TopicMastery.accuracy_mastery), func.count(TopicMastery.student_id),
            func.sum(TopicMastery.questions_attempted),
        )
        .group_by(TopicMastery.subject, TopicMastery.topic)
        .having(func.sum(TopicMastery.questions_attempted) >= MIN_TOPIC_SAMPLE)
        .order_by(func.avg(TopicMastery.accuracy_mastery).asc())
        .limit(5)
        .all()
    )
    weakest_topics = [
        WeakestTopicItem(subject=subject, topic=topic, average_accuracy_mastery=float(avg_mastery), student_count=student_count)
        for subject, topic, avg_mastery, student_count, _ in rows
    ]

    return DashboardSummary(
        active_students=active_students, new_enrollments_7d=new_enrollments_7d,
        total_batches=total_batches, active_batches=active_batches, weakest_topics=weakest_topics,
    )


@router.get("/overview/summary", response_model=PlatformAnalytics)
def get_platform_analytics(
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> PlatformAnalytics:
    """Real cross-cohort trends, computed on read (no summary table to keep
    in sync) — acceptable at this platform's real scale (a few hundred
    students, per Phase 4's live data), not a design meant to scale to
    millions of rows."""
    thirty_days_ago = datetime.now(timezone.utc) - timedelta(days=30)

    signups = (
        db.query(func.date(Profile.created_at), func.count(Profile.id))
        .filter(Profile.role == "student", Profile.created_at >= thirty_days_ago)
        .group_by(func.date(Profile.created_at))
        .order_by(func.date(Profile.created_at))
        .all()
    )
    submitted = (
        db.query(func.date(Attempt.submitted_at), func.count(Attempt.id))
        .filter(Attempt.status == "submitted", Attempt.submitted_at >= thirty_days_ago)
        .group_by(func.date(Attempt.submitted_at))
        .order_by(func.date(Attempt.submitted_at))
        .all()
    )

    all_submitted = db.query(Attempt).filter(Attempt.status == "submitted").all()
    scores = [float(a.score) for a in all_submitted if a.score is not None]

    subject_rows = (
        db.query(Question.subject, AttemptAnswer.is_correct)
        .join(AttemptAnswer, AttemptAnswer.question_id == Question.id)
        .join(Attempt, Attempt.id == AttemptAnswer.attempt_id)
        .filter(Attempt.status == "submitted", AttemptAnswer.is_correct.isnot(None))
        .all()
    )
    by_subject: dict[str, list[bool]] = defaultdict(list)
    for subject, is_correct in subject_rows:
        by_subject[subject or "Unclassified"].append(is_correct)
    subject_performance = [
        SubjectPerformance(subject=s, accuracy=sum(v) / len(v), attempt_answer_count=len(v))
        for s, v in sorted(by_subject.items())
    ]

    total_signups = db.query(Profile).filter(Profile.role == "student").count()
    enrolled = db.query(Profile).filter(Profile.role == "student", Profile.plan_status != "none").count()
    attempt_counts_by_student = dict(
        db.query(Attempt.student_id, func.count(Attempt.id))
        .filter(Attempt.status == "submitted")
        .group_by(Attempt.student_id)
        .all()
    )
    took_first_test = len(attempt_counts_by_student)
    repeat_test_taker = sum(1 for c in attempt_counts_by_student.values() if c >= 2)

    return PlatformAnalytics(
        signups_by_day=[DailyCount(date=str(d), count=c) for d, c in signups],
        submitted_attempts_by_day=[DailyCount(date=str(d), count=c) for d, c in submitted],
        total_attempts=len(all_submitted),
        average_score=(sum(scores) / len(scores)) if scores else None,
        subject_performance=subject_performance,
        funnel=PlatformFunnel(
            signups=total_signups, enrolled=enrolled, took_first_test=took_first_test, repeat_test_taker=repeat_test_taker
        ),
    )
