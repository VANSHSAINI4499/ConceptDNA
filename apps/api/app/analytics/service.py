import uuid
from sqlalchemy.orm import Session, selectinload

from app.analytics.schemas import (
    DifficultyPerformance,
    OverallStats,
    StudentAnalyticsResponse,
    SubjectPerformance,
    TestProgressionItem,
    TopicPerformance,
)
from app.questions.models import Question
from app.tests.models import Attempt, AttemptAnswer, Test


def compute_student_analytics(db: Session, student_id: uuid.UUID) -> StudentAnalyticsResponse:
    # 1. Fetch all submitted attempts for this student with their answers & questions
    submitted_attempts = (
        db.query(Attempt)
        .options(selectinload(Attempt.answers), selectinload(Attempt.test).selectinload(Test.questions))
        .filter(Attempt.student_id == student_id, Attempt.status == "submitted")
        .order_by(Attempt.submitted_at.asc())
        .all()
    )

    tests_completed = len(submitted_attempts)

    # If no submitted attempts, return baseline structure
    if tests_completed == 0:
        return StudentAnalyticsResponse(
            overall=OverallStats(
                tests_completed=0,
                questions_attempted=0,
                questions_correct=0,
                accuracy_percentage=None,
                average_score=None,
                average_time_per_question_seconds=None,
            ),
            subjects=[
                SubjectPerformance(subject="Physics", questions_attempted=0, questions_correct=0),
                SubjectPerformance(subject="Chemistry", questions_attempted=0, questions_correct=0),
                SubjectPerformance(subject="Botany", questions_attempted=0, questions_correct=0),
                SubjectPerformance(subject="Zoology", questions_attempted=0, questions_correct=0),
            ],
            difficulties=[
                DifficultyPerformance(difficulty="easy", questions_attempted=0, questions_correct=0),
                DifficultyPerformance(difficulty="medium", questions_attempted=0, questions_correct=0),
                DifficultyPerformance(difficulty="hard", questions_attempted=0, questions_correct=0),
            ],
            topics=[],
            progression=[],
        )

    # Collect attempt answers with answered status
    all_answers: list[AttemptAnswer] = []
    scores: list[float] = []
    for att in submitted_attempts:
        if att.score is not None:
            scores.append(float(att.score))
        for ans in att.answers:
            if ans.selected_option_id is not None:
                all_answers.append(ans)

    # Fetch question metadata for these answers
    question_ids = {ans.question_id for ans in all_answers}
    questions_by_id = (
        {q.id: q for q in db.query(Question).filter(Question.id.in_(question_ids)).all()}
        if question_ids
        else {}
    )

    # Overall metrics
    questions_attempted = len(all_answers)
    questions_correct = sum(1 for ans in all_answers if ans.is_correct is True)
    accuracy_percentage = (
        round((questions_correct / questions_attempted) * 100, 1)
        if questions_attempted > 0
        else None
    )
    average_score = round(sum(scores) / len(scores), 1) if scores else None

    timing_answers = [
        ans.time_spent_seconds
        for ans in all_answers
        if ans.time_spent_seconds and ans.time_spent_seconds > 0
    ]
    average_time = (
        round(sum(timing_answers) / len(timing_answers), 1)
        if timing_answers
        else None
    )

    overall = OverallStats(
        tests_completed=tests_completed,
        questions_attempted=questions_attempted,
        questions_correct=questions_correct,
        accuracy_percentage=accuracy_percentage,
        average_score=average_score,
        average_time_per_question_seconds=average_time,
    )

    # Subject aggregation
    subject_map: dict[str, dict] = {
        "Physics": {"attempted": 0, "correct": 0, "times": []},
        "Chemistry": {"attempted": 0, "correct": 0, "times": []},
        "Botany": {"attempted": 0, "correct": 0, "times": []},
        "Zoology": {"attempted": 0, "correct": 0, "times": []},
    }

    # Difficulty aggregation
    difficulty_map: dict[str, dict] = {
        "easy": {"attempted": 0, "correct": 0},
        "medium": {"attempted": 0, "correct": 0},
        "hard": {"attempted": 0, "correct": 0},
    }

    # Topic aggregation: (subject, chapter, topic) -> dict
    topic_map: dict[tuple[str, str | None, str | None], dict] = {}

    for ans in all_answers:
        q = questions_by_id.get(ans.question_id)
        if not q:
            continue

        subj = (q.subject or "Other").strip()
        if subj not in subject_map:
            subject_map[subj] = {"attempted": 0, "correct": 0, "times": []}
        subject_map[subj]["attempted"] += 1
        if ans.is_correct is True:
            subject_map[subj]["correct"] += 1
        if ans.time_spent_seconds and ans.time_spent_seconds > 0:
            subject_map[subj]["times"].append(ans.time_spent_seconds)

        diff = (q.difficulty or "medium").lower().strip()
        if diff in difficulty_map:
            difficulty_map[diff]["attempted"] += 1
            if ans.is_correct is True:
                difficulty_map[diff]["correct"] += 1

        if q.chapter or q.topic:
            key = (subj, q.chapter, q.topic)
            if key not in topic_map:
                topic_map[key] = {"attempted": 0, "correct": 0}
            topic_map[key]["attempted"] += 1
            if ans.is_correct is True:
                topic_map[key]["correct"] += 1

    subjects_res = []
    for s_name, data in subject_map.items():
        att_cnt = data["attempted"]
        corr_cnt = data["correct"]
        acc = round((corr_cnt / att_cnt) * 100, 1) if att_cnt > 0 else None
        avg_t = round(sum(data["times"]) / len(data["times"]), 1) if data["times"] else None
        subjects_res.append(
            SubjectPerformance(
                subject=s_name,
                questions_attempted=att_cnt,
                questions_correct=corr_cnt,
                accuracy_percentage=acc,
                average_time_seconds=avg_t,
            )
        )

    difficulties_res = []
    for d_name in ["easy", "medium", "hard"]:
        data = difficulty_map[d_name]
        att_cnt = data["attempted"]
        corr_cnt = data["correct"]
        acc = round((corr_cnt / att_cnt) * 100, 1) if att_cnt > 0 else None
        difficulties_res.append(
            DifficultyPerformance(
                difficulty=d_name,
                questions_attempted=att_cnt,
                questions_correct=corr_cnt,
                accuracy_percentage=acc,
            )
        )

    topics_res = []
    for (subj, chap, top), data in topic_map.items():
        att_cnt = data["attempted"]
        corr_cnt = data["correct"]
        acc = round((corr_cnt / att_cnt) * 100, 1) if att_cnt > 0 else None
        topics_res.append(
            TopicPerformance(
                subject=subj,
                chapter=chap,
                topic=top,
                questions_attempted=att_cnt,
                questions_correct=corr_cnt,
                accuracy_percentage=acc,
            )
        )
    topics_res.sort(key=lambda t: t.questions_attempted, reverse=True)

    # Progression items
    progression_res = []
    for att in submitted_attempts:
        test = att.test
        if not test or not att.submitted_at:
            continue
        q_count = len(test.questions)
        marking_scheme = (test.config or {}).get("marking_scheme", {})
        correct_pts = marking_scheme.get("correct", 4)
        max_possible = q_count * correct_pts

        ans_answered = [a for a in att.answers if a.selected_option_id is not None]
        ans_correct = sum(1 for a in ans_answered if a.is_correct is True)
        att_acc = round((ans_correct / len(ans_answered)) * 100, 1) if ans_answered else None
        tot_time = sum(a.time_spent_seconds or 0 for a in att.answers)

        progression_res.append(
            TestProgressionItem(
                test_id=str(test.id),
                attempt_id=str(att.id),
                test_type=test.test_type,
                submitted_at=att.submitted_at,
                score=float(att.score) if att.score is not None else 0.0,
                max_possible_score=max_possible,
                accuracy_percentage=att_acc,
                time_spent_seconds=tot_time,
                subject=(test.config or {}).get("subject"),
                question_count=q_count,
            )
        )

    return StudentAnalyticsResponse(
        overall=overall,
        subjects=subjects_res,
        difficulties=difficulties_res,
        topics=topics_res,
        progression=progression_res,
    )
