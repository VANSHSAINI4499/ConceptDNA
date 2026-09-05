from pydantic import BaseModel


class WeakestTopicItem(BaseModel):
    subject: str
    topic: str
    average_accuracy_mastery: float
    student_count: int


class DashboardSummary(BaseModel):
    active_students: int
    new_enrollments_7d: int
    total_batches: int
    active_batches: int
    weakest_topics: list[WeakestTopicItem]


class DailyCount(BaseModel):
    date: str
    count: int


class SubjectPerformance(BaseModel):
    subject: str
    accuracy: float
    attempt_answer_count: int


class PlatformFunnel(BaseModel):
    signups: int
    enrolled: int
    took_first_test: int
    repeat_test_taker: int


class PlatformAnalytics(BaseModel):
    signups_by_day: list[DailyCount]
    submitted_attempts_by_day: list[DailyCount]
    total_attempts: int
    average_score: float | None
    subject_performance: list[SubjectPerformance]
    funnel: PlatformFunnel
