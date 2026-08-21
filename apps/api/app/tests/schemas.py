from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

TestTypeLiteral = Literal["diagnostic", "practice", "mock"]
TestStatusLiteral = Literal["in_progress", "submitted", "abandoned"]
AttemptStatusLiteral = Literal["in_progress", "submitted", "abandoned"]
DifficultyLiteral = Literal["easy", "medium", "hard"]
# Same values as app.questions.models.QUESTION_TYPES/OPTION_TYPES — not
# imported directly since app.tests deliberately doesn't depend on
# app.admin's schema layer; this is the same shape the Question model itself
# already enforces.
QuestionTypeLiteral = Literal[
    "single_correct",
    "assertion_reason",
    "statement_pair",
    "match_following",
    "multi_statement_count",
    "multi_part_numerical",
    "image_dependent",
]
OptionTypeLiteral = Literal["text", "image", "latex"]


class PracticeConfig(BaseModel):
    subject: str
    chapter: str | None = None
    topic: str | None = None
    count: int = Field(ge=1, le=180)
    difficulty_mix: dict[DifficultyLiteral, float] = Field(
        description="Fractions of `count` per difficulty, e.g. {'easy': 0.3, 'medium': 0.5, 'hard': 0.2}."
    )


class TestCreateRequest(BaseModel):
    test_type: TestTypeLiteral
    # Required for practice (student-configured); ignored for diagnostic/mock,
    # which use a fixed preset — see app/tests/service.py.
    config: PracticeConfig | None = None


class TestResponse(BaseModel):
    id: str
    test_type: TestTypeLiteral
    status: TestStatusLiteral
    config: dict
    question_count: int
    # Lets the frontend resolve which Attempt to show on the result page (or
    # resume) without a separate "find my attempt for this test" endpoint.
    latest_attempt_id: str | None
    score: float | None = None
    created_at: datetime
    started_at: datetime | None
    submitted_at: datetime | None


class StudentOptionResponse(BaseModel):
    id: str
    option_type: OptionTypeLiteral
    content: str
    # A real, admin-cropped asset (see admin/router.py's crop-image
    # endpoint) — None until an admin has cropped it, in which case the
    # frontend falls back to `content` (the AI-written description).
    image_url: str | None
    order_index: int
    label: str | None
    # Always None while a test is still in_progress — a Student must never
    # see the answer key while taking a test (Rules.md's spirit: server is
    # the source of truth for scoring; the client shouldn't even be handed
    # the answer to check against). Only populated once the parent Test's
    # own status is "submitted" (see _test_detail_response), at which point
    # the student is only ever looking at the read-only Solutions view —
    # the exam-player page itself already redirects away from a submitted
    # test before this response could reach it mid-attempt.
    is_correct: bool | None = None


class StudentQuestionResponse(BaseModel):
    id: str
    order_index: int
    question_type: QuestionTypeLiteral
    stem_text: str | None
    options: list[StudentOptionResponse]
    # None when the source crop is a full-page fallback (crop_source ==
    # "full_page") rather than a real per-question crop ("manual"/"embedded")
    # — showing an irrelevant scanned page with unrelated neighboring
    # questions is worse than showing nothing.
    image_url: str | None
    # Real AI-generated, admin-approval-gated explanation text — same gating
    # as is_correct above: only populated once the test is submitted.
    explanation: str | None = None


class TestDetailResponse(TestResponse):
    questions: list[StudentQuestionResponse]


class SubmitAnswerRequest(BaseModel):
    question_id: str
    selected_option_id: str | None = None
    time_spent_seconds: int | None = None


class AttemptAnswerResponse(BaseModel):
    question_id: str
    selected_option_id: str | None
    is_correct: bool | None
    time_spent_seconds: int | None
    answered_at: datetime | None


class AttemptResponse(BaseModel):
    id: str
    test_id: str
    status: AttemptStatusLiteral
    started_at: datetime
    submitted_at: datetime | None
    score: float | None


class AttemptDetailResponse(AttemptResponse):
    answers: list[AttemptAnswerResponse]


class AttemptResultResponse(BaseModel):
    attempt_id: str
    score: float
    max_possible_score: float
    total_questions: int
    correct_count: int
    wrong_count: int
    unattempted_count: int
