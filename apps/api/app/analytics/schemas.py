from datetime import datetime
from pydantic import BaseModel


class OverallStats(BaseModel):
    tests_completed: int
    questions_attempted: int
    questions_correct: int
    accuracy_percentage: float | None = None
    average_score: float | None = None
    average_time_per_question_seconds: float | None = None


class SubjectPerformance(BaseModel):
    subject: str
    questions_attempted: int
    questions_correct: int
    accuracy_percentage: float | None = None
    average_time_seconds: float | None = None


class DifficultyPerformance(BaseModel):
    difficulty: str
    questions_attempted: int
    questions_correct: int
    accuracy_percentage: float | None = None


class TopicPerformance(BaseModel):
    subject: str
    chapter: str | None = None
    topic: str | None = None
    questions_attempted: int
    questions_correct: int
    accuracy_percentage: float | None = None


class TestProgressionItem(BaseModel):
    test_id: str
    attempt_id: str
    test_type: str
    submitted_at: datetime
    score: float
    max_possible_score: int
    accuracy_percentage: float | None = None
    time_spent_seconds: int
    # The practice subject the student chose (Test.config["subject"] — see
    # app/tests/service.py's generate_test). None for diagnostic/mock, which
    # span all subjects — same "All Subjects" convention Test History
    # already uses (history-client.tsx: `config.subject || "All Subjects"`).
    subject: str | None = None
    # Total questions in the test (not just attempted) — lets a consumer
    # compute a real average-time-per-question without guessing the
    # question count back out of max_possible_score/marking-scheme.
    question_count: int


class StudentAnalyticsResponse(BaseModel):
    overall: OverallStats
    subjects: list[SubjectPerformance]
    difficulties: list[DifficultyPerformance]
    topics: list[TopicPerformance]
    progression: list[TestProgressionItem]


class TopicMasteryItem(BaseModel):
    topic: str
    accuracy_mastery: float
    speed_mastery: float
    confidence: float
    questions_attempted: int
    questions_correct: int


class SubjectMastery(BaseModel):
    subject: str
    topics: list[TopicMasteryItem]


class LearningDnaResponse(BaseModel):
    subjects: list[SubjectMastery]
    # False until at least one topic has a mastery row — lets the frontend
    # show an honest "not enough data yet" state instead of an empty helix.
    has_data: bool
