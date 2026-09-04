"""Structured ingestion report (plan §3/§4 JSON shape).

`success`/`status` describe whether the RUN completed structurally (no
paper-level blocking error — failed pairing, or an unexplained gap across
every source). They are independent of how many individual questions ended
up `needs_review` — that per-record count is data inside a successful,
"completed" report, not a reason to flip the top-level flag (plan §5: a
flagged record is still persisted/reported, never treated as if the whole
run failed because of it).
"""

from app.ai_pipeline.pdf_ingest.mapping import MappingResult
from app.ai_pipeline.pdf_ingest.validation import ValidationSummary


def build_report(mapping_result: MappingResult, validation: ValidationSummary) -> dict:
    if validation.paper_level_errors:
        return {
            "success": False,
            "status": "needs_review",
            "errors": list(validation.paper_level_errors),
        }

    subjects: dict[str, int] = {}
    for q in mapping_result.questions:
        if q.subject:
            subjects[q.subject] = subjects.get(q.subject, 0) + 1

    checks_by_number = {o.question_number: o for o in validation.outcomes}
    answers_mapped = sum(1 for o in validation.outcomes if 3 not in o.checks_failed)
    explanations_mapped = sum(1 for o in validation.outcomes if 4 not in o.checks_failed)

    # Explanation state, separate from the question's own review status
    # (fix (a)). "clean" is shippable as-is once persisted; "corrupted" is
    # the real 4b-ii vision-recovery queue; "empty" is a genuine
    # source-side gap. These three always sum to total_questions.
    explanation_quality: dict[str, int] = {"clean": 0, "corrupted": 0, "empty": 0}
    for o in validation.outcomes:
        explanation_quality[o.explanation_quality] = explanation_quality.get(o.explanation_quality, 0) + 1

    return {
        "success": True,
        "status": "completed",
        "standard": mapping_result.standard_used,
        "total_questions": validation.total_questions,
        "subjects": subjects,
        "answers_mapped": answers_mapped,
        "explanations_mapped": explanations_mapped,
        "explanation_quality": explanation_quality,
        "duplicates": validation.duplicate_count,
        "needs_review": validation.needs_review_count,
    }
