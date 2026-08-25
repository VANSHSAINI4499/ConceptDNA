"""Unit coverage for Phase 9's PDF report generation (app/tests/pdf.py).
Same MagicMock/SimpleNamespace, no-real-DB style as the rest of app/tests.
"""

from datetime import datetime, timezone
from types import SimpleNamespace

from app.tests.pdf import _build_insights, _escape, _format_duration, _test_display_name, generate_attempt_report_pdf


def _report(**overrides):
    defaults = dict(
        score=8.0,
        max_possible_score=20,
        accuracy_percentage=66.7,
        correct_count=2,
        wrong_count=1,
        unattempted_count=2,
        time_taken_seconds=185,
        subject_breakdown=[
            {"subject": "Physics", "total": 3, "correct": 2, "wrong": 0, "unattempted": 1, "accuracy_percentage": 100.0},
            {"subject": "Chemistry", "total": 2, "correct": 0, "wrong": 1, "unattempted": 1, "accuracy_percentage": 0.0},
        ],
        difficulty_breakdown=[
            {"difficulty": "easy", "total": 3, "correct": 2, "wrong": 1, "unattempted": 0, "accuracy_percentage": 66.7},
            {"difficulty": "hard", "total": 2, "correct": 0, "wrong": 0, "unattempted": 2, "accuracy_percentage": None},
        ],
        question_breakdown=[
            {"question_id": "q1", "order_index": 0, "subject": "Physics", "difficulty": "easy",
             "is_correct": True, "time_spent_seconds": 45},
            {"question_id": "q2", "order_index": 1, "subject": "Chemistry", "difficulty": "hard",
             "is_correct": None, "time_spent_seconds": None},
        ],
        generated_at=datetime(2026, 8, 25, 12, 30, 0, tzinfo=timezone.utc).isoformat(),
    )
    defaults.update(overrides)
    return defaults


def test_format_duration():
    assert _format_duration(45) == "45s"
    assert _format_duration(125) == "2m 5s"
    assert _format_duration(3725) == "1h 2m 5s"


def test_test_display_name_includes_subject_for_practice():
    test = SimpleNamespace(test_type="practice", config={"subject": "Physics"})
    assert _test_display_name(test) == "Practice Test — Physics"


def test_test_display_name_omits_subject_when_absent():
    test = SimpleNamespace(test_type="mock", config={})
    assert _test_display_name(test) == "Mock Test"


def test_build_insights_identifies_strongest_and_weakest_subject():
    insights = _build_insights(_report())
    joined = " ".join(insights)
    assert "Physics" in joined and "100.0%" in joined
    assert "Chemistry" in joined and "0.0%" in joined


def test_build_insights_flags_unattempted_questions():
    insights = _build_insights(_report(unattempted_count=3))
    assert any("3 question" in line for line in insights)


def test_build_insights_falls_back_when_nothing_attempted():
    report = _report(
        correct_count=0, wrong_count=0, unattempted_count=5,
        subject_breakdown=[
            {"subject": "Physics", "total": 5, "correct": 0, "wrong": 0, "unattempted": 5, "accuracy_percentage": None},
        ],
    )
    insights = _build_insights(report)
    assert any("unattempted" in line.lower() for line in insights)


def test_generate_attempt_report_pdf_produces_valid_pdf_bytes():
    test = SimpleNamespace(test_type="practice", config={"subject": "Physics"})
    pdf_bytes = generate_attempt_report_pdf("Ananya Singh", test, _report())

    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 500  # sanity: not an empty/broken document


def test_escape_neutralizes_markup_tags():
    """Regression test for a real SSRF: ReportLab's Paragraph text is parsed
    as restricted XML/mini-HTML, and its <img src="..."> tag fetches remote
    URLs server-side. student_name is free text a student sets themselves
    (POST /auth/complete-signup, only length-constrained) and flows
    unescaped into a Paragraph before this fix."""
    malicious = '<img src="http://169.254.169.254/latest/meta-data/"/>'
    escaped = _escape(malicious)
    assert "<img" not in escaped
    assert "&lt;img" in escaped


def test_generate_attempt_report_pdf_handles_malicious_student_name_safely():
    test = SimpleNamespace(test_type="practice", config={"subject": "Physics"})
    malicious_name = '<img src="http://evil.example/x.png" width="1" height="1"/>'
    pdf_bytes = generate_attempt_report_pdf(malicious_name, test, _report())
    assert pdf_bytes.startswith(b"%PDF-")


def test_generate_attempt_report_pdf_handles_large_question_set():
    """A Mock test has 180 questions — the question-wise table must span
    multiple pages without erroring (repeatRows relies on the table being
    splittable, not fixed to one page)."""
    test = SimpleNamespace(test_type="mock", config={})
    report = _report(
        question_breakdown=[
            {"question_id": f"q{i}", "order_index": i, "subject": "Physics", "difficulty": "easy",
             "is_correct": i % 2 == 0, "time_spent_seconds": 40}
            for i in range(180)
        ],
    )
    pdf_bytes = generate_attempt_report_pdf("Ananya Singh", test, report)
    assert pdf_bytes.startswith(b"%PDF-")
