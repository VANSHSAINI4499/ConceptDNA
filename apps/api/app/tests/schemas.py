from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

TestTypeLiteral = Literal["diagnostic", "practice", "mock", "milestone"]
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
    # Optional (Phase 8, phases_of_question.md): when omitted, the server
    # derives a mix from this student's real TopicMastery for the chosen
    # subject/topic (app/analytics/mastery.py's recommend_difficulty_mix)
    # instead of requiring the caller to already know a good one.
    difficulty_mix: dict[DifficultyLiteral, float] | None = Field(
        default=None,
        description="Fractions of `count` per difficulty, e.g. {'easy': 0.3, 'medium': 0.5, 'hard': 0.2}. "
        "Omit to let the server personalize it from this student's mastery data.",
    )
    # "Practice Similar" from a bookmark (phases_of_question.md Phase 3):
    # excludes specific question IDs from selection — e.g. the bookmarked
    # question itself, so it isn't just re-served. This is a narrow,
    # explicit exclusion list, not the general "never repeat anything
    # already seen" policy (that's Phase 7's job, applied by default
    # across all selection, not opted into per-request like this).
    exclude_question_ids: list[str] | None = None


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
    # Phase 7: None only for a test generated before this field existed —
    # those keep their pre-existing untimed behavior rather than being
    # retroactively cut off (see app/tests/service.py's generate_test).
    duration_seconds: int | None = None
    # Phase 10: denormalized from the latest attempt's persisted report
    # (Attempt.report, Phase 8) — same reasoning as `score` above being
    # denormalized here already: Test History lists many tests at once, and
    # this avoids an N+1 GET /attempts/{id}/report per row. None for a
    # test with no submitted attempt, or one submitted before Phase 8.
    accuracy_percentage: float | None = None
    time_taken_seconds: int | None = None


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
    # Structured-question-content initiative, Phase 4: the type-specific
    # payload (Phase 2's app.ai_pipeline.question_structure shapes — e.g.
    # match_following's {"list_i": {...}, "list_ii": {...}}). Safe to show
    # during an in-progress attempt, same as stem_text/options: it's the
    # question's own content, never the answer. None whenever
    # question_type is single_correct or the structure couldn't be
    # confidently parsed (Phase 2/3) — the frontend falls back to
    # stem_text-only rendering in that case.
    structured_content: dict[str, Any] | None = None
    # Structured-question-content initiative, Phase 4 follow-up: stem_text
    # up to (not including) the content structured_content already covers
    # — e.g. "Match List-I with List-II." rather than the full prose dump
    # that repeats every list item stem_text also contains. Real user
    # report, 2026-09-18: without this the same content rendered twice
    # (once as a wall of text, once in the clean table/blocks). Always
    # None when structured_content is None — the frontend must fall back
    # to the full stem_text in that case, never show a truncated question.
    intro_text: str | None = None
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
    # Phase 7: both None when the parent test has no duration_seconds
    # recorded (untimed, pre-Phase-7 test). remaining_seconds is always
    # computed fresh server-side at response time — never trust a
    # previously-fetched value or the client's own clock (see
    # app/tests/service.py's attempt_remaining_seconds).
    expires_at: datetime | None = None
    remaining_seconds: int | None = None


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


# --- Phase 8: individual test performance report ---
# Mirrors the dict shape app/tests/service.py's _build_attempt_report
# persists into attempts.report — generated once at submit time, never
# recomputed/overwritten afterward.


class QuestionPerformanceItem(BaseModel):
    question_id: str
    order_index: int
    subject: str
    difficulty: str
    is_correct: bool | None  # None means unattempted
    time_spent_seconds: int | None


class SubjectPerformanceItem(BaseModel):
    subject: str
    total: int
    correct: int
    wrong: int
    unattempted: int
    accuracy_percentage: float | None


class DifficultyPerformanceItem(BaseModel):
    difficulty: str
    total: int
    correct: int
    wrong: int
    unattempted: int
    accuracy_percentage: float | None


class AttemptReportResponse(BaseModel):
    attempt_id: str
    test_id: str
    total_questions: int
    correct_count: int
    wrong_count: int
    unattempted_count: int
    score: float
    max_possible_score: float
    accuracy_percentage: float
    time_taken_seconds: int
    subject_breakdown: list[SubjectPerformanceItem]
    difficulty_breakdown: list[DifficultyPerformanceItem]
    question_breakdown: list[QuestionPerformanceItem]
    generated_at: datetime


# --- Mistake Book: a read view over already-persisted AttemptAnswer rows
# (app/tests/service.py's list_student_mistakes), never a separate table —
# every field here already exists on Question/Option/AttemptAnswer.


class MistakeItem(BaseModel):
    question_id: str
    test_id: str
    attempt_id: str
    subject: str
    chapter: str | None
    topic: str | None
    difficulty: str | None
    question_type: QuestionTypeLiteral
    stem_text: str | None
    image_url: str | None
    selected_option_id: str | None
    selected_option_content: str | None
    selected_option_label: str | None
    correct_option_id: str | None
    correct_option_content: str | None
    correct_option_label: str | None
    explanation: str | None
    # How many of the student's submitted attempts have this question
    # marked wrong — the same question re-answered incorrectly across
    # multiple tests collapses to one item here (see list_student_mistakes)
    # rather than one row per occurrence.
    times_wrong: int
    last_attempted_at: datetime | None


class MistakeBookResponse(BaseModel):
    items: list[MistakeItem]
    total: int
