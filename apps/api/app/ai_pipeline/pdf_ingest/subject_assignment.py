"""Subject assignment (plan §7 Phase 5): detect subject section headers/
boundaries in the document; fixed ranges are a fallback for this specific
paper format only, never a hardcoded rule for all future papers.

Real finding, checked before writing this module: the Questions PDF itself
carries no subject-name headers anywhere — only topic names ("Structure of
Atom", "Units and Measurements"), which vary paper-to-paper and would force
a hardcoded topic->subject lookup table, exactly what the plan warns
against. The Answer Key PDF DOES carry real, explicit subject headers
("(PHYSICS)", "(CHEMISTRY)", "(BOTANY)", "(ZOOLOGY)") bounding contiguous
question-number ranges — already captured as `subject_hint` by
answer_key_parser.py. That header detection, sourced from the paired
solutions document rather than the question document, is the real signal
used here; fixed ranges only cover a question left unanswered by the
answer key (should not happen on a complete paper, but the answer key
itself may have gaps on a partial/corrupted upload).
"""

from dataclasses import dataclass

from app.ai_pipeline.pdf_ingest.answer_key_parser import ParsedAnswer

VALID_SUBJECTS = ("Physics", "Chemistry", "Botany", "Zoology")

# Normalizes the answer-key's literal printed header text ("(PHYSICS)") to
# the product's canonical casing. Not a classification rule — just a
# capitalization mapping for the one vocabulary this fixture actually uses.
_HEADER_TO_SUBJECT = {"PHYSICS": "Physics", "CHEMISTRY": "Chemistry", "BOTANY": "Botany", "ZOOLOGY": "Zoology"}


@dataclass(frozen=True)
class SubjectAssignment:
    question_number: int
    subject: str | None
    source: str  # "answer_key_header" | "fixed_range_fallback" | "unresolved"
    needs_review: bool


def assign_subjects(
    answers: list[ParsedAnswer],
    expected_max: int,
    fixed_range_fallback: dict[str, tuple[int, int]] | None = None,
) -> list[SubjectAssignment]:
    """`fixed_range_fallback` must be explicitly passed by the caller for a
    known paper format (e.g. this fixture's {"Physics": (1, 45), ...}) — it
    is never a module-level default, so a future, differently-shaped paper
    can't silently inherit this fixture's ranges."""
    by_number = {a.question_number: a for a in answers}
    results = []
    for n in range(1, expected_max + 1):
        ans = by_number.get(n)
        header = ans.subject_hint if ans else None
        subject = _HEADER_TO_SUBJECT.get(header) if header else None
        if subject:
            results.append(SubjectAssignment(n, subject, "answer_key_header", needs_review=False))
            continue

        fallback_subject = None
        if fixed_range_fallback:
            for subj, (lo, hi) in fixed_range_fallback.items():
                if lo <= n <= hi:
                    fallback_subject = subj
                    break
        if fallback_subject:
            results.append(SubjectAssignment(n, fallback_subject, "fixed_range_fallback", needs_review=True))
        else:
            results.append(SubjectAssignment(n, None, "unresolved", needs_review=True))
    return results
