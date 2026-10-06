import uuid

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session, selectinload

from app.ai_pipeline.question_structure import compute_intro_text
from app.auth.models import Profile
from app.core import storage
from app.core.db import get_db
from app.core.security import require_active_plan
from app.questions.models import Question
from app.tests.models import Attempt, Test
from app.tests.pdf import generate_attempt_report_pdf
from app.tests.schemas import (
    AttemptAnswerResponse,
    AttemptDetailResponse,
    AttemptReportResponse,
    AttemptResponse,
    AttemptResultResponse,
    MistakeBookResponse,
    MistakeItem,
    StudentOptionResponse,
    StudentQuestionResponse,
    SubmitAnswerRequest,
    TestCreateRequest,
    TestDetailResponse,
    TestResponse,
)
from app.tests.service import (
    AttemptExpiredError,
    InsufficientQuestionsError,
    StudentStandardNotSetError,
    attempt_expires_at,
    attempt_remaining_seconds,
    finalize_attempt,
    generate_test,
    list_student_mistakes,
    start_attempt,
    submit_answer,
)

router = APIRouter(prefix="/tests", tags=["tests"])

# Only a real per-question crop is worth showing a student — a "full_page"
# fallback crop is a whole scanned page with unrelated neighboring questions
# still visible. Shared by _test_detail_response and the Mistake Book below.
SHOWABLE_CROP_SOURCES = {"manual", "embedded"}


def _question_figure_url(q: Question) -> str | None:
    """The figure a student sees with this question: an auto-detected figure
    crop (pdf_ingest/figures.py, stored under extra["figure_image_key"]) if
    there is one, else the older per-question crop — never a full page."""
    extra = q.extra or {}
    if extra.get("figure_image_key"):
        return storage.presigned_url(extra["figure_image_key"])
    if extra.get("crop_source") in SHOWABLE_CROP_SOURCES:
        return storage.presigned_url(q.source_page_image_url)
    return None


def _test_response(test: Test) -> TestResponse:
    latest_attempt = max(test.attempts, key=lambda a: a.started_at) if test.attempts else None
    latest_report = latest_attempt.report if latest_attempt else None
    return TestResponse(
        id=str(test.id),
        test_type=test.test_type,
        status=test.status,
        config=test.config or {},
        question_count=len(test.questions),
        latest_attempt_id=str(latest_attempt.id) if latest_attempt else None,
        score=float(latest_attempt.score) if latest_attempt and latest_attempt.score is not None else None,
        created_at=test.created_at,
        started_at=test.started_at,
        submitted_at=test.submitted_at,
        duration_seconds=(test.config or {}).get("duration_seconds"),
        accuracy_percentage=latest_report.get("accuracy_percentage") if latest_report else None,
        time_taken_seconds=latest_report.get("time_taken_seconds") if latest_report else None,
    )


def _test_detail_response(db: Session, test: Test) -> TestDetailResponse:
    # TestQuestion has no `question` relationship (Phase 1's schema only
    # defined test_id/question_id/order_index) — batch-fetch instead of
    # per-row db.get() to avoid N+1.
    tqs = sorted(test.questions, key=lambda tq: tq.order_index)
    questions_by_id = {
        q.id: q
        for q in db.query(Question)
        .options(selectinload(Question.options))
        .filter(Question.id.in_([tq.question_id for tq in tqs]))
    }
    # The answer key (is_correct per option, explanation per question) is
    # only ever safe to reveal once the test is submitted — the exam-player
    # page already redirects away from a submitted test before rendering,
    # so gating here (rather than a separate endpoint) can't leak answers
    # mid-attempt.
    reveal_answers = test.status == "submitted"

    questions = []
    for tq in tqs:
        q = questions_by_id[tq.question_id]
        image_url = _question_figure_url(q)
        explanation = (q.extra or {}).get("answer_key", {}).get("explanation") if reveal_answers else None
        questions.append(
            StudentQuestionResponse(
                id=str(q.id),
                order_index=tq.order_index,
                question_type=q.question_type,
                stem_text=q.stem_text,
                structured_content=q.structured_content,
                intro_text=compute_intro_text(q.question_type, q.stem_text or "") if q.structured_content else None,
                options=[
                    StudentOptionResponse(
                        id=str(o.id),
                        option_type=o.option_type,
                        content=o.content,
                        image_url=storage.presigned_url(o.image_url) if o.image_url else None,
                        order_index=o.order_index,
                        label=o.label,
                        is_correct=o.is_correct if reveal_answers else None,
                    )
                    for o in sorted(q.options, key=lambda o: o.order_index)
                ],
                image_url=image_url,
                explanation=explanation,
            )
        )
    base = _test_response(test)
    return TestDetailResponse(**base.model_dump(), questions=questions)


def _attempt_response(attempt: Attempt) -> AttemptResponse:
    return AttemptResponse(
        id=str(attempt.id),
        test_id=str(attempt.test_id),
        status=attempt.status,
        started_at=attempt.started_at,
        submitted_at=attempt.submitted_at,
        score=float(attempt.score) if attempt.score is not None else None,
        # Computed fresh on every response — see attempt_remaining_seconds's
        # docstring for why this, not a stored/cached value, is what the
        # frontend timer must treat as the source of truth.
        expires_at=attempt_expires_at(attempt),
        remaining_seconds=attempt_remaining_seconds(attempt),
    )


def _attempt_detail_response(attempt: Attempt) -> AttemptDetailResponse:
    base = _attempt_response(attempt)
    answers = [
        AttemptAnswerResponse(
            question_id=str(a.question_id),
            selected_option_id=str(a.selected_option_id) if a.selected_option_id else None,
            is_correct=a.is_correct,
            time_spent_seconds=a.time_spent_seconds,
            answered_at=a.answered_at,
        )
        for a in attempt.answers
    ]
    return AttemptDetailResponse(**base.model_dump(), answers=answers)


def _get_own_test(db: Session, test_id: uuid.UUID, student: Profile) -> Test:
    test = db.get(Test, test_id)
    if test is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such test."})
    if test.student_id != student.id:
        raise HTTPException(status_code=403, detail={"code": "forbidden", "message": "Not your test."})
    return test


def _get_own_attempt(db: Session, attempt_id: uuid.UUID, student: Profile) -> Attempt:
    attempt = db.get(Attempt, attempt_id)
    if attempt is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such attempt."})
    if attempt.student_id != student.id:
        raise HTTPException(status_code=403, detail={"code": "forbidden", "message": "Not your attempt."})
    return attempt


@router.post("", response_model=TestResponse, status_code=201)
def create_test(
    body: TestCreateRequest,
    student: Profile = Depends(require_active_plan),
    db: Session = Depends(get_db),
) -> TestResponse:
    try:
        test = generate_test(db, student.id, body.test_type, body.config)
    except StudentStandardNotSetError as exc:
        raise HTTPException(
            status_code=400, detail={"code": "standard_not_set", "message": str(exc)}
        ) from exc
    except InsufficientQuestionsError as exc:
        raise HTTPException(
            status_code=400, detail={"code": "insufficient_questions", "message": str(exc)}
        ) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail={"code": "invalid_request", "message": str(exc)}) from exc
    return _test_response(test)


@router.get("", response_model=list[TestResponse])
def list_student_tests(
    test_type: str | None = None,
    status: str | None = None,
    student: Profile = Depends(require_active_plan),
    db: Session = Depends(get_db),
) -> list[TestResponse]:
    query = (
        db.query(Test)
        .options(selectinload(Test.attempts), selectinload(Test.questions))
        .filter(Test.student_id == student.id)
    )
    if test_type:
        query = query.filter(Test.test_type == test_type)
    if status:
        query = query.filter(Test.status == status)
    tests = query.order_by(Test.created_at.desc()).all()
    return [_test_response(t) for t in tests]


@router.get("/{test_id}", response_model=TestDetailResponse)
def get_test(
    test_id: uuid.UUID,
    student: Profile = Depends(require_active_plan),
    db: Session = Depends(get_db),
) -> TestDetailResponse:
    test = _get_own_test(db, test_id, student)
    return _test_detail_response(db, test)


@router.post("/{test_id}/start", response_model=AttemptResponse, status_code=201)
def start_test_attempt(
    test_id: uuid.UUID,
    student: Profile = Depends(require_active_plan),
    db: Session = Depends(get_db),
) -> AttemptResponse:
    test = _get_own_test(db, test_id, student)
    attempt = start_attempt(db, test)
    return _attempt_response(attempt)


attempts_router = APIRouter(prefix="/attempts", tags=["tests"])


@attempts_router.get("/{attempt_id}", response_model=AttemptDetailResponse)
def get_attempt(
    attempt_id: uuid.UUID,
    student: Profile = Depends(require_active_plan),
    db: Session = Depends(get_db),
) -> AttemptDetailResponse:
    attempt = _get_own_attempt(db, attempt_id, student)
    return _attempt_detail_response(attempt)


@attempts_router.patch("/{attempt_id}/answers", response_model=AttemptAnswerResponse)
def patch_attempt_answer(
    attempt_id: uuid.UUID,
    body: SubmitAnswerRequest,
    student: Profile = Depends(require_active_plan),
    db: Session = Depends(get_db),
) -> AttemptAnswerResponse:
    attempt = _get_own_attempt(db, attempt_id, student)
    if attempt.status != "in_progress":
        raise HTTPException(
            status_code=400,
            detail={"code": "attempt_not_in_progress", "message": "This attempt has already been submitted."},
        )

    question_id = uuid.UUID(body.question_id)
    valid_question_ids = {tq.question_id for tq in attempt.test.questions}
    if question_id not in valid_question_ids:
        raise HTTPException(
            status_code=400,
            detail={"code": "question_not_in_test", "message": "That question is not part of this test."},
        )

    selected_option_id = uuid.UUID(body.selected_option_id) if body.selected_option_id else None
    try:
        answer = submit_answer(db, attempt, question_id, selected_option_id, body.time_spent_seconds)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail={"code": "invalid_option", "message": str(exc)}) from exc
    except AttemptExpiredError as exc:
        # The one real enforcement point for Phase 7 (Phase-Prompts.md): no
        # new answer is ever recorded once the server's own clock says time
        # is up, regardless of what the client's timer displays or what the
        # client's system clock has been set to.
        raise HTTPException(status_code=400, detail={"code": "attempt_expired", "message": str(exc)}) from exc

    return AttemptAnswerResponse(
        question_id=str(answer.question_id),
        selected_option_id=str(answer.selected_option_id) if answer.selected_option_id else None,
        is_correct=answer.is_correct,
        time_spent_seconds=answer.time_spent_seconds,
        answered_at=answer.answered_at,
    )


@attempts_router.post("/{attempt_id}/submit", response_model=AttemptResultResponse)
def submit_test_attempt(
    attempt_id: uuid.UUID,
    student: Profile = Depends(require_active_plan),
    db: Session = Depends(get_db),
) -> AttemptResultResponse:
    attempt = _get_own_attempt(db, attempt_id, student)
    if attempt.status != "in_progress":
        raise HTTPException(
            status_code=400,
            detail={"code": "attempt_not_in_progress", "message": "This attempt has already been submitted."},
        )
    result = finalize_attempt(db, attempt)
    return AttemptResultResponse(**result)


def _get_own_reported_attempt(db: Session, attempt_id: uuid.UUID, student: Profile) -> Attempt:
    """Same ownership check as _get_own_attempt, plus the "does a report
    actually exist" guard shared by the JSON and PDF endpoints below — an
    attempt that isn't submitted yet, or one submitted before Phase 8's
    report field existed, has nothing to return either way."""
    attempt = _get_own_attempt(db, attempt_id, student)
    if attempt.status != "submitted" or attempt.report is None:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "report_not_available",
                "message": "No performance report is available for this attempt yet.",
            },
        )
    return attempt


@attempts_router.get("/{attempt_id}/report", response_model=AttemptReportResponse)
def get_attempt_report(
    attempt_id: uuid.UUID,
    student: Profile = Depends(require_active_plan),
    db: Session = Depends(get_db),
) -> AttemptReportResponse:
    """Phase 8 (Phase-Prompts.md): the persisted per-attempt performance
    report — never recomputed here, just read back exactly as
    finalize_attempt generated it at submit time."""
    attempt = _get_own_reported_attempt(db, attempt_id, student)
    return AttemptReportResponse(attempt_id=str(attempt.id), test_id=str(attempt.test_id), **attempt.report)


@attempts_router.get("/{attempt_id}/report/pdf")
def get_attempt_report_pdf(
    attempt_id: uuid.UUID,
    student: Profile = Depends(require_active_plan),
    db: Session = Depends(get_db),
) -> Response:
    """Phase 9 (Phase-Prompts.md): the same persisted report as
    GET /report, rendered to PDF. student_name comes from the authenticated
    Profile row, everything else from the frozen report snapshot — nothing
    here is ever taken from the request (Rules.md: server is the source of
    truth, doubly so for a document meant to be a trustworthy record)."""
    attempt = _get_own_reported_attempt(db, attempt_id, student)
    pdf_bytes = generate_attempt_report_pdf(student.full_name, attempt.test, attempt.report)
    filename = f"conceptdna-{attempt.test.test_type}-report-{attempt.id}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


mistakes_router = APIRouter(prefix="/mistakes", tags=["tests"])


@mistakes_router.get("", response_model=MistakeBookResponse)
def get_mistake_book(
    student: Profile = Depends(require_active_plan),
    db: Session = Depends(get_db),
) -> MistakeBookResponse:
    """Every question `student` has ever answered incorrectly across their
    own submitted attempts, aggregated across tests (not scoped to any one
    test/session — see list_student_mistakes). Built entirely from
    already-persisted AttemptAnswer/Question/Option rows; nothing here is
    a separate mistake-tracking table."""
    wrong_answers = list_student_mistakes(db, student.id)
    if not wrong_answers:
        return MistakeBookResponse(items=[], total=0)

    question_ids = {answer.question_id for answer, _ in wrong_answers}
    questions_by_id = {
        q.id: q
        for q in db.query(Question)
        .options(selectinload(Question.options))
        .filter(Question.id.in_(question_ids))
    }

    items: list[MistakeItem] = []
    for answer, times_wrong in wrong_answers:
        q = questions_by_id.get(answer.question_id)
        if q is None:
            # Question row was hard-deleted after the attempt was recorded
            # (RESTRICT on the FK makes this practically impossible today,
            # but a defensive skip beats a 500 on a page a student expects
            # to always load).
            continue

        options_by_id = {o.id: o for o in q.options}
        selected = options_by_id.get(answer.selected_option_id)
        correct = next((o for o in q.options if o.is_correct), None)
        image_url = _question_figure_url(q)
        explanation = (q.extra or {}).get("answer_key", {}).get("explanation")

        items.append(
            MistakeItem(
                question_id=str(q.id),
                test_id=str(answer.attempt.test_id),
                attempt_id=str(answer.attempt_id),
                subject=q.subject or "Unknown",
                chapter=q.chapter,
                topic=q.topic,
                difficulty=q.difficulty,
                question_type=q.question_type,
                stem_text=q.stem_text,
                image_url=image_url,
                selected_option_id=str(selected.id) if selected else None,
                selected_option_content=selected.content if selected else None,
                selected_option_label=selected.label if selected else None,
                correct_option_id=str(correct.id) if correct else None,
                correct_option_content=correct.content if correct else None,
                correct_option_label=correct.label if correct else None,
                explanation=explanation,
                times_wrong=times_wrong,
                last_attempted_at=answer.answered_at,
            )
        )

    return MistakeBookResponse(items=items, total=len(items))
