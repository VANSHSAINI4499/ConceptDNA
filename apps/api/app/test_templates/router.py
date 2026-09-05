import uuid
from collections import defaultdict

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.audit.service import log_admin_action
from app.auth.models import Profile
from app.core.db import get_db
from app.core.pagination import Page, PageParams
from app.core.security import require_admin
from app.questions.models import Question
from app.students.models import Batch
from app.test_templates.models import TestTemplate, TestTemplateAssignment, TestTemplateQuestion
from app.test_templates.schemas import (
    AssignTemplateRequest,
    AssignTemplateResponse,
    ExtendWindowRequest,
    LiveAttemptItem,
    SetTemplateQuestionsRequest,
    TemplateAnalyticsItem,
    TemplateAssignmentItem,
    TestTemplateCreate,
    TestTemplateResponse,
    TestTemplateUpdate,
)
from app.tests.models import Attempt, AttemptAnswer, Test, TestQuestion
from app.tests.service import attempt_remaining_seconds, finalize_attempt

router = APIRouter(prefix="/admin", tags=["test-templates"])


def _template_response(t: TestTemplate, question_count: int) -> TestTemplateResponse:
    return TestTemplateResponse(
        id=str(t.id), name=t.name, test_type=t.test_type, standard=t.standard, config=t.config,
        status=t.status, available_from=t.available_from, available_until=t.available_until,
        question_count=question_count, created_by=str(t.created_by), created_at=t.created_at, updated_at=t.updated_at,
    )


def _question_count(db: Session, template_id: uuid.UUID) -> int:
    return db.query(TestTemplateQuestion).filter(TestTemplateQuestion.template_id == template_id).count()


def _question_counts(db: Session, template_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
    """Batched form of a per-template question count — one grouped query
    for a page of templates instead of one .count() query per row."""
    if not template_ids:
        return {}
    rows = (
        db.query(TestTemplateQuestion.template_id, func.count(TestTemplateQuestion.id))
        .filter(TestTemplateQuestion.template_id.in_(template_ids))
        .group_by(TestTemplateQuestion.template_id)
        .all()
    )
    return dict(rows)


@router.get("/test-templates", response_model=Page[TestTemplateResponse])
def list_test_templates(
    status: str | None = Query(default=None),
    test_type: str | None = Query(default=None),
    standard: str | None = Query(default=None),
    params: PageParams = Depends(),
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Page[TestTemplateResponse]:
    query = db.query(TestTemplate)
    if status is not None:
        query = query.filter(TestTemplate.status == status)
    if test_type is not None:
        query = query.filter(TestTemplate.test_type == test_type)
    if standard is not None:
        query = query.filter(TestTemplate.standard == standard)
    total = query.count()
    rows = query.order_by(TestTemplate.created_at.desc()).offset(params.offset).limit(params.page_size).all()
    counts = _question_counts(db, [t.id for t in rows])
    return Page(
        items=[_template_response(t, counts.get(t.id, 0)) for t in rows],
        total=total, page=params.page, page_size=params.page_size,
    )


@router.post("/test-templates", response_model=TestTemplateResponse, status_code=201)
def create_test_template(
    body: TestTemplateCreate,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> TestTemplateResponse:
    template = TestTemplate(
        id=uuid.uuid4(), name=body.name, test_type=body.test_type, standard=body.standard,
        config=body.config.model_dump(), created_by=admin.id,
    )
    db.add(template)
    db.flush()
    log_admin_action(db, admin.id, "test_template.create", "test_template", str(template.id), {"name": template.name})
    db.commit()
    db.refresh(template)
    return _template_response(template, 0)


@router.get("/test-templates/{template_id}", response_model=TestTemplateResponse)
def get_test_template(
    template_id: uuid.UUID,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> TestTemplateResponse:
    template = db.get(TestTemplate, template_id)
    if template is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such test template."})
    return _template_response(template, _question_count(db, template.id))


@router.patch("/test-templates/{template_id}", response_model=TestTemplateResponse)
def update_test_template(
    template_id: uuid.UUID,
    body: TestTemplateUpdate,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> TestTemplateResponse:
    template = db.get(TestTemplate, template_id)
    if template is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such test template."})
    if template.status != "draft":
        raise HTTPException(
            status_code=400,
            detail={"code": "not_editable", "message": f"Only a draft template can be edited (current: {template.status})."},
        )
    if body.name is not None:
        template.name = body.name
    if body.config is not None:
        template.config = body.config.model_dump()
    if body.available_from is not None:
        template.available_from = body.available_from
    if body.available_until is not None:
        template.available_until = body.available_until
    log_admin_action(db, admin.id, "test_template.update", "test_template", str(template.id))
    db.commit()
    db.refresh(template)
    return _template_response(template, _question_count(db, template.id))


@router.put("/test-templates/{template_id}/questions", response_model=TestTemplateResponse)
def set_test_template_questions(
    template_id: uuid.UUID,
    body: SetTemplateQuestionsRequest,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> TestTemplateResponse:
    """Replaces the template's question set wholesale — manual pick, from
    the same approved+non-retired question bank Question Bank browses
    (GET /admin/questions?status=approved). Only a draft template's set can
    change; a published template's set is frozen so a student already
    assigned it never sees it silently change under them."""
    template = db.get(TestTemplate, template_id)
    if template is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such test template."})
    if template.status != "draft":
        raise HTTPException(
            status_code=400,
            detail={"code": "not_editable", "message": f"Only a draft template's questions can change (current: {template.status})."},
        )
    question_uuids = [uuid.UUID(x) for x in body.question_ids]
    questions = db.query(Question).filter(Question.id.in_(question_uuids)).all()
    found_ids = {q.id for q in questions}
    missing = [x for x in question_uuids if x not in found_ids]
    if missing:
        raise HTTPException(
            status_code=422,
            detail={"code": "invalid_question_ids", "message": f"No such question(s): {missing}", "field": "question_ids"},
        )
    not_approved = [str(q.id) for q in questions if q.status != "approved" or q.is_retired]
    if not_approved:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "not_eligible",
                "message": f"Only approved, non-retired questions can be added: {not_approved}",
                "field": "question_ids",
            },
        )
    wrong_standard = [str(q.id) for q in questions if q.standard != template.standard]
    if wrong_standard:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "standard_mismatch",
                "message": f"This template is {template.standard} — these questions aren't: {wrong_standard}",
                "field": "question_ids",
            },
        )

    db.query(TestTemplateQuestion).filter(TestTemplateQuestion.template_id == template.id).delete()
    for i, qid in enumerate(question_uuids):
        db.add(TestTemplateQuestion(id=uuid.uuid4(), template_id=template.id, question_id=qid, order_index=i))
    log_admin_action(
        db, admin.id, "test_template.set_questions", "test_template", str(template.id), {"count": len(question_uuids)}
    )
    db.commit()
    return _template_response(template, len(question_uuids))


@router.post("/test-templates/{template_id}/publish", response_model=TestTemplateResponse)
def publish_test_template(
    template_id: uuid.UUID,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> TestTemplateResponse:
    template = db.get(TestTemplate, template_id)
    if template is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such test template."})
    if template.status != "draft":
        raise HTTPException(
            status_code=400,
            detail={"code": "invalid_status", "message": f"Only a draft template can be published (current: {template.status})."},
        )
    count = _question_count(db, template.id)
    if count == 0:
        raise HTTPException(
            status_code=400,
            detail={"code": "no_questions", "message": "Add at least one question before publishing."},
        )
    target = template.config.get("question_count")
    if target is not None and count < target:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "insufficient_questions",
                "message": f"This template is configured for {target} questions but only has {count}.",
            },
        )
    template.status = "published"
    log_admin_action(db, admin.id, "test_template.publish", "test_template", str(template.id))
    db.commit()
    db.refresh(template)
    return _template_response(template, count)


@router.post("/test-templates/{template_id}/archive", response_model=TestTemplateResponse)
def archive_test_template(
    template_id: uuid.UUID,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> TestTemplateResponse:
    template = db.get(TestTemplate, template_id)
    if template is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such test template."})
    template.status = "archived"
    log_admin_action(db, admin.id, "test_template.archive", "test_template", str(template.id))
    db.commit()
    db.refresh(template)
    return _template_response(template, _question_count(db, template.id))


@router.post("/test-templates/{template_id}/duplicate", response_model=TestTemplateResponse, status_code=201)
def duplicate_test_template(
    template_id: uuid.UUID,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> TestTemplateResponse:
    original = db.get(TestTemplate, template_id)
    if original is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such test template."})
    copy = TestTemplate(
        id=uuid.uuid4(), name=f"{original.name} (copy)", test_type=original.test_type, standard=original.standard,
        config=dict(original.config), created_by=admin.id,
    )
    db.add(copy)
    db.flush()
    originals = (
        db.query(TestTemplateQuestion)
        .filter(TestTemplateQuestion.template_id == original.id)
        .order_by(TestTemplateQuestion.order_index)
        .all()
    )
    for q in originals:
        db.add(TestTemplateQuestion(id=uuid.uuid4(), template_id=copy.id, question_id=q.question_id, order_index=q.order_index))
    log_admin_action(db, admin.id, "test_template.duplicate", "test_template", str(copy.id), {"from": str(original.id)})
    db.commit()
    db.refresh(copy)
    return _template_response(copy, len(originals))


@router.post("/test-templates/{template_id}/assign", response_model=AssignTemplateResponse)
def assign_test_template(
    template_id: uuid.UUID,
    body: AssignTemplateRequest,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AssignTemplateResponse:
    """Immediately fans out a real Test + TestQuestion set (the existing,
    unchanged student pipeline) for every targeted student not already
    assigned this template. Only a published template can be assigned —
    its question set is frozen, so every student gets the exact same test."""
    template = db.get(TestTemplate, template_id)
    if template is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such test template."})
    if template.status != "published":
        raise HTTPException(
            status_code=400,
            detail={"code": "not_published", "message": "Only a published template can be assigned."},
        )
    if not body.batch_id and not body.student_ids:
        raise HTTPException(
            status_code=422,
            detail={"code": "missing_target", "message": "Provide batch_id or student_ids."},
        )

    target_ids: set[uuid.UUID] = set()
    batch_uuid: uuid.UUID | None = None
    if body.batch_id:
        batch_uuid = uuid.UUID(body.batch_id)
        batch = db.get(Batch, batch_uuid)
        if batch is None:
            raise HTTPException(status_code=422, detail={"code": "invalid_batch", "message": "No such batch.", "field": "batch_id"})
        students = db.query(Profile).filter(Profile.batch_id == batch_uuid, Profile.role == "student").all()
        target_ids.update(s.id for s in students)
    if body.student_ids:
        target_ids.update(uuid.UUID(x) for x in body.student_ids)

    already_assigned = {
        row[0]
        for row in db.query(Test.student_id).filter(Test.template_id == template.id, Test.student_id.in_(target_ids)).all()
    }
    remaining = target_ids - already_assigned

    # A batch can hold mixed standards (e.g. a general/dropper batch) —
    # silently skip a student whose own standard doesn't match the
    # template's rather than fanning out a test they were never meant to
    # take, or hard-failing the whole assignment over one mismatched student.
    remaining_profiles = db.query(Profile).filter(Profile.id.in_(remaining)).all() if remaining else []
    wrong_standard = {p.id for p in remaining_profiles if p.standard != template.standard}
    to_assign = remaining - wrong_standard

    template_questions = (
        db.query(TestTemplateQuestion)
        .filter(TestTemplateQuestion.template_id == template.id)
        .order_by(TestTemplateQuestion.order_index)
        .all()
    )
    for student_id in to_assign:
        test = Test(
            id=uuid.uuid4(), test_type=template.test_type, student_id=student_id, status="in_progress",
            config=template.config, template_id=template.id,
        )
        db.add(test)
        db.flush()
        for tq in template_questions:
            db.add(TestQuestion(id=uuid.uuid4(), test_id=test.id, question_id=tq.question_id, order_index=tq.order_index))

    db.add(
        TestTemplateAssignment(
            id=uuid.uuid4(), template_id=template.id, batch_id=batch_uuid,
            student_id=uuid.UUID(body.student_ids[0]) if body.student_ids and len(body.student_ids) == 1 and not body.batch_id else None,
            assigned_by=admin.id, student_count=len(to_assign),
        )
    )
    log_admin_action(
        db, admin.id, "test_template.assign", "test_template", str(template.id),
        {
            "assigned_count": len(to_assign), "already_assigned_count": len(already_assigned),
            "skipped_wrong_standard_count": len(wrong_standard),
        },
    )
    db.commit()
    return AssignTemplateResponse(
        assigned_count=len(to_assign), already_assigned_count=len(already_assigned),
        skipped_wrong_standard_count=len(wrong_standard),
    )


@router.get("/test-templates/{template_id}/assignments", response_model=list[TemplateAssignmentItem])
def list_template_assignments(
    template_id: uuid.UUID,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[TemplateAssignmentItem]:
    rows = (
        db.query(TestTemplateAssignment)
        .filter(TestTemplateAssignment.template_id == template_id)
        .order_by(TestTemplateAssignment.assigned_at.desc())
        .all()
    )
    batch_ids = {r.batch_id for r in rows if r.batch_id}
    student_ids = {r.student_id for r in rows if r.student_id}
    batches_by_id = {b.id: b for b in db.query(Batch).filter(Batch.id.in_(batch_ids)).all()} if batch_ids else {}
    students_by_id = {p.id: p for p in db.query(Profile).filter(Profile.id.in_(student_ids)).all()} if student_ids else {}
    return [
        TemplateAssignmentItem(
            id=str(r.id), batch_id=str(r.batch_id) if r.batch_id else None,
            batch_name=batches_by_id[r.batch_id].name if r.batch_id in batches_by_id else None,
            student_id=str(r.student_id) if r.student_id else None,
            student_name=students_by_id[r.student_id].full_name if r.student_id in students_by_id else None,
            student_count=r.student_count, assigned_at=r.assigned_at,
        )
        for r in rows
    ]


@router.post("/test-templates/{template_id}/extend-window", response_model=TestTemplateResponse)
def extend_template_window(
    template_id: uuid.UUID,
    body: ExtendWindowRequest,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> TestTemplateResponse:
    """Adjusts a published template's availability window without touching
    its frozen name/config/question set — the one edit allowed after
    publish, for exactly the "extend the window" Live Tests action."""
    template = db.get(TestTemplate, template_id)
    if template is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such test template."})
    if template.status == "archived":
        raise HTTPException(status_code=400, detail={"code": "invalid_status", "message": "This template is archived."})
    template.available_until = body.available_until
    log_admin_action(db, admin.id, "test_template.extend_window", "test_template", str(template.id))
    db.commit()
    db.refresh(template)
    return _template_response(template, _question_count(db, template.id))


# --- Live Tests ---


@router.get("/live-tests", response_model=list[LiveAttemptItem])
def list_live_tests(
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[LiveAttemptItem]:
    """In-progress attempts at an admin-assigned test only (Test.template_id
    is set) — a student's own private practice/diagnostic/mock session is
    deliberately not surfaced here."""
    rows = (
        db.query(Attempt, Test, TestTemplate)
        .join(Test, Test.id == Attempt.test_id)
        .join(TestTemplate, TestTemplate.id == Test.template_id)
        .filter(Attempt.status == "in_progress", Test.template_id.isnot(None))
        .order_by(Attempt.started_at.asc())
        .all()
    )
    student_ids = {attempt.student_id for attempt, _, _ in rows}
    students_by_id = {p.id: p for p in db.query(Profile).filter(Profile.id.in_(student_ids)).all()} if student_ids else {}
    return [
        LiveAttemptItem(
            attempt_id=str(attempt.id), student_id=str(attempt.student_id),
            student_name=students_by_id[attempt.student_id].full_name if attempt.student_id in students_by_id else "—",
            template_id=str(template.id), template_name=template.name, started_at=attempt.started_at,
            remaining_seconds=attempt_remaining_seconds(attempt),
        )
        for attempt, test, template in rows
    ]


@router.post("/live-tests/{attempt_id}/force-submit")
def force_submit_attempt(
    attempt_id: uuid.UUID,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """Administratively submits a stuck in-progress attempt — reuses the
    exact same finalize_attempt a student's own auto-submit-at-zero calls,
    never a separate scoring path."""
    attempt = db.get(Attempt, attempt_id)
    if attempt is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such attempt."})
    if attempt.status != "in_progress":
        raise HTTPException(
            status_code=400,
            detail={"code": "invalid_status", "message": f"Attempt is already {attempt.status}."},
        )
    report = finalize_attempt(db, attempt)
    log_admin_action(db, admin.id, "attempt.force_submit", "attempt", str(attempt.id))
    db.commit()
    return {"status": "submitted", "score": report.get("score")}


# --- Test Analytics ---


@router.get("/test-templates/{template_id}/analytics", response_model=TemplateAnalyticsItem)
def get_template_analytics(
    template_id: uuid.UUID,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> TemplateAnalyticsItem:
    template = db.get(TestTemplate, template_id)
    if template is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such test template."})

    tests = db.query(Test).filter(Test.template_id == template.id).all()
    test_ids = [t.id for t in tests]
    attempts = db.query(Attempt).filter(Attempt.test_id.in_(test_ids)).all() if test_ids else []
    submitted = [a for a in attempts if a.status == "submitted"]
    scores = [float(a.score) for a in submitted if a.score is not None]

    student_ids = {a.student_id for a in submitted}
    students_by_id = {p.id: p for p in db.query(Profile).filter(Profile.id.in_(student_ids)).all()} if student_ids else {}
    top = sorted(
        [{"student_name": students_by_id[a.student_id].full_name if a.student_id in students_by_id else "—", "score": float(a.score)}
         for a in submitted if a.score is not None],
        key=lambda x: x["score"], reverse=True,
    )[:10]

    attempt_ids = [a.id for a in submitted]
    answers = (
        db.query(AttemptAnswer, Question.chapter)
        .join(Question, Question.id == AttemptAnswer.question_id)
        .filter(AttemptAnswer.attempt_id.in_(attempt_ids))
        .all()
        if attempt_ids
        else []
    )
    by_chapter: dict[str, list[bool]] = defaultdict(list)
    for answer, chapter in answers:
        if answer.is_correct is not None:
            by_chapter[chapter or "Unclassified"].append(answer.is_correct)
    chapter_accuracy = {c: sum(v) / len(v) for c, v in by_chapter.items()}

    return TemplateAnalyticsItem(
        template_id=str(template.id), template_name=template.name, attempt_count=len(attempts),
        submitted_count=len(submitted), average_score=(sum(scores) / len(scores)) if scores else None,
        top_scores=top, chapter_accuracy=chapter_accuracy,
    )
