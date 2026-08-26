"""Phase 9 (Phase-Prompts.md): renders the persisted per-attempt
performance report (app/tests/service.py's _build_attempt_report, via
Attempt.report) into a downloadable PDF.

Deliberately takes only already-trusted, backend-persisted data as input —
`student_name` from the authenticated Profile row, `test` from the DB,
`report` from Attempt.report — never anything the client could have sent
in the request. Nothing here is computed from live/mutable state either:
every number comes straight from the frozen report snapshot, so the PDF
for a given attempt reads identically no matter when it's downloaded.
"""

from datetime import datetime, timedelta, timezone
from io import BytesIO
from xml.sax.saxutils import escape as _xml_escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.tests.models import Test

INK = colors.HexColor("#14182B")
INK_60 = colors.HexColor("#6B6F80")
HELIX = colors.HexColor("#17A398")
PAPER_MUTED = colors.HexColor("#F6F3EC")
GRID = colors.HexColor("#E5E5E5")

# Same canonical display timezone as the web app's lib/formatDateTime.ts —
# `report["generated_at"]` is stored/serialized in UTC (submitted_at =
# datetime.now(timezone.utc) at finalize_attempt), and printing that
# straight through .strftime() without converting first can print the
# wrong calendar date for a submission near midnight IST. A fixed offset
# (not zoneinfo) is used deliberately: IST has no DST, and this avoids
# depending on the `tzdata` package being installed on the host OS.
DISPLAY_TIME_ZONE = timezone(timedelta(hours=5, minutes=30))


def _escape(text: str) -> str:
    """ReportLab's Paragraph text is parsed as a restricted XML/mini-HTML
    markup language — an unescaped `<img src="http://...">` in any dynamic
    string interpolated into a Paragraph would make the server fetch that
    URL while rendering the PDF (a real SSRF, not theoretical: full_name is
    free text the student sets themselves via /auth/complete-signup, only
    length-constrained). Every dynamic string interpolated into a Paragraph
    below must go through this first — Table cell strings (not wrapped in
    Paragraph) don't need it, they're drawn as plain text, not parsed as
    markup."""
    return _xml_escape(text)


def _test_display_name(test: Test) -> str:
    config = test.config or {}
    subject = config.get("subject")
    label = f"{test.test_type.title()} Test"
    return f"{label} — {subject}" if subject else label


def _format_duration(total_seconds: int) -> str:
    hrs, rem = divmod(max(0, total_seconds), 3600)
    mins, secs = divmod(rem, 60)
    if hrs:
        return f"{hrs}h {mins}m {secs}s"
    if mins:
        return f"{mins}m {secs}s"
    return f"{secs}s"


def _build_insights(report: dict) -> list[str]:
    """Small, purely arithmetic observations derived from the report's own
    already-frozen numbers — no AI call, no live data. Over-engineering to
    add a model dependency for a couple of derived sentences."""
    insights: list[str] = []

    attempted_subjects = [s for s in report["subject_breakdown"] if s["accuracy_percentage"] is not None]
    if attempted_subjects:
        strongest = max(attempted_subjects, key=lambda s: s["accuracy_percentage"])
        weakest = min(attempted_subjects, key=lambda s: s["accuracy_percentage"])
        insights.append(f"Strongest subject: {strongest['subject']} ({strongest['accuracy_percentage']}% accuracy).")
        if weakest["subject"] != strongest["subject"]:
            insights.append(
                f"Weakest subject: {weakest['subject']} ({weakest['accuracy_percentage']}% accuracy) — "
                "focus practice here."
            )

    attempted_count = report["correct_count"] + report["wrong_count"]
    if attempted_count:
        avg_time = report["time_taken_seconds"] / attempted_count
        insights.append(f"Average time per attempted question: {avg_time:.0f} seconds.")

    if report["unattempted_count"] > 0:
        insights.append(
            f"{report['unattempted_count']} question(s) were left unattempted — "
            "attempting more can improve your overall score."
        )

    if not insights:
        insights.append("Not enough attempted questions yet to generate insights.")
    return insights


def _styled_table(rows: list[list[str]], col_widths: list[float] | None = None) -> Table:
    table = Table(rows, colWidths=col_widths, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), INK),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, GRID),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PAPER_MUTED]),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return table


def generate_attempt_report_pdf(student_name: str, test: Test, report: dict) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, topMargin=20 * mm, bottomMargin=20 * mm, leftMargin=18 * mm, rightMargin=18 * mm,
        title=f"ConceptDNA Test Report — {student_name}",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("ReportTitle", parent=styles["Title"], fontSize=18, textColor=INK, spaceAfter=4)
    meta_style = ParagraphStyle("Meta", parent=styles["Normal"], fontSize=10, textColor=INK_60)
    heading_style = ParagraphStyle(
        "SectionHeading", parent=styles["Heading2"], fontSize=12, textColor=INK, spaceBefore=14, spaceAfter=6
    )
    normal_style = styles["Normal"]
    small_style = ParagraphStyle("Small", parent=styles["Normal"], fontSize=8, textColor=INK_60)

    test_name = _test_display_name(test)
    generated_at = datetime.fromisoformat(report["generated_at"]).astimezone(DISPLAY_TIME_ZONE)

    story = [
        Paragraph("ConceptDNA — Test Performance Report", title_style),
        Paragraph(
            f"{_escape(student_name)} &nbsp;·&nbsp; {_escape(test_name)} &nbsp;·&nbsp; "
            f"{generated_at.strftime('%d %B %Y')}",
            meta_style,
        ),
        Spacer(1, 8 * mm),
        Paragraph("Summary", heading_style),
        _styled_table(
            [
                ["Metric", "Value"],
                ["Total Score", f"{report['score']} / {report['max_possible_score']}"],
                ["Accuracy", f"{report['accuracy_percentage']}%"],
                ["Correct", str(report["correct_count"])],
                ["Incorrect", str(report["wrong_count"])],
                ["Unattempted", str(report["unattempted_count"])],
                ["Time Taken", _format_duration(report["time_taken_seconds"])],
            ],
            col_widths=[60 * mm, 100 * mm],
        ),
        Paragraph("Subject-wise Performance", heading_style),
        _styled_table(
            [["Subject", "Total", "Correct", "Wrong", "Unattempted", "Accuracy"]]
            + [
                [
                    s["subject"], str(s["total"]), str(s["correct"]), str(s["wrong"]), str(s["unattempted"]),
                    f"{s['accuracy_percentage']}%" if s["accuracy_percentage"] is not None else "—",
                ]
                for s in report["subject_breakdown"]
            ]
        ),
        Paragraph("Difficulty-wise Performance", heading_style),
        _styled_table(
            [["Difficulty", "Total", "Correct", "Wrong", "Unattempted", "Accuracy"]]
            + [
                [
                    d["difficulty"].title(), str(d["total"]), str(d["correct"]), str(d["wrong"]),
                    str(d["unattempted"]),
                    f"{d['accuracy_percentage']}%" if d["accuracy_percentage"] is not None else "—",
                ]
                for d in report["difficulty_breakdown"]
            ]
        ),
        Paragraph("Key Insights", heading_style),
    ]

    for line in _build_insights(report):
        story.append(Paragraph(f"• {_escape(line)}", normal_style))

    story.append(Paragraph("Question-wise Performance", heading_style))
    question_rows = [["#", "Subject", "Difficulty", "Result", "Time (s)"]]
    for q in report["question_breakdown"]:
        result = "Correct" if q["is_correct"] is True else "Incorrect" if q["is_correct"] is False else "Unattempted"
        question_rows.append(
            [
                str(q["order_index"] + 1), q["subject"], q["difficulty"].title(), result,
                str(q["time_spent_seconds"]) if q["time_spent_seconds"] is not None else "—",
            ]
        )
    story.append(_styled_table(question_rows, col_widths=[12 * mm, 48 * mm, 30 * mm, 30 * mm, 25 * mm]))

    story.append(Spacer(1, 8 * mm))
    story.append(Paragraph("Generated by ConceptDNA from verified backend result data.", small_style))

    doc.build(story)
    return buffer.getvalue()
