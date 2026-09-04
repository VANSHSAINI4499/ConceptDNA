"""Deterministic test-paper metadata extraction (plan §3's reference table).
Confirmed live: both fixture PDFs carry this exact block verbatim (the
question paper on its cover page, the answer key in its footer) —
"M.MARKS: 720 / DATE: 14/06/2026 / DURATION: 180 Minutes / Phase-2 /
Milestone Test-01 / WEEKDAY / 11th NEET". `test_code` is deliberately not
parsed here — confirmed absent from both PDFs' text content; it exists only
in the filename (see filename_metadata.py).
"""

import re
from dataclasses import dataclass

MARKS_RE = re.compile(r"M\.?\s*MARKS\s*:\s*(?P<marks>\d+)", re.IGNORECASE)
DATE_RE = re.compile(r"DATE\s*:\s*(?P<date>\d{1,2}/\d{1,2}/\d{4})", re.IGNORECASE)
DURATION_RE = re.compile(r"DURATION\s*:\s*(?P<duration>\d+)\s*Min", re.IGNORECASE)
PHASE_RE = re.compile(r"\bPhase-?\s*(?P<phase>\d+)\b", re.IGNORECASE)
# "Milestone Test-01" as printed — this is the plan's `test_name`, an
# unrelated string collision with this codebase's own "milestone" feature
# (Test.test_type == "milestone"); captured verbatim as data, never
# interpreted as that feature (see Phase 1/2 audit finding (c)).
TEST_NAME_RE = re.compile(r"\b([A-Za-z]+\s+Test-\d+)\b")
STANDARD_HINT_RE = re.compile(r"\b(\d{1,2}(?:st|nd|rd|th))\s+NEET\b", re.IGNORECASE)
MARKING_RE = re.compile(r"correct answer will give\s*(?P<pos>\d+)\s*Mark.*?(?P<neg>\d+)\s*Mark\s*will be deducted", re.IGNORECASE | re.DOTALL)
TOTAL_QUESTIONS_RE = re.compile(r"contains\s*(?P<total>\d+)\s*multiple choice questions", re.IGNORECASE)


@dataclass(frozen=True)
class ParsedMetadata:
    max_marks: int | None
    test_date_raw: str | None  # DD/MM/YYYY as printed — normalization is Phase 5/8, not here
    duration_minutes: int | None
    phase: str | None
    test_name: str | None
    standard_hint: str | None  # e.g. "11th" — corroborating signal only, same caveat as filename_metadata
    marking_positive: int | None
    marking_negative: int | None
    total_questions: int | None


def parse_metadata(text: str) -> ParsedMetadata:
    marks_m = MARKS_RE.search(text)
    date_m = DATE_RE.search(text)
    duration_m = DURATION_RE.search(text)
    phase_m = PHASE_RE.search(text)
    name_m = TEST_NAME_RE.search(text)
    standard_m = STANDARD_HINT_RE.search(text)
    marking_m = MARKING_RE.search(text)
    total_m = TOTAL_QUESTIONS_RE.search(text)

    return ParsedMetadata(
        max_marks=int(marks_m.group("marks")) if marks_m else None,
        test_date_raw=date_m.group("date") if date_m else None,
        duration_minutes=int(duration_m.group("duration")) if duration_m else None,
        phase=phase_m.group("phase") if phase_m else None,
        test_name=name_m.group(1) if name_m else None,
        standard_hint=standard_m.group(1) if standard_m else None,
        marking_positive=int(marking_m.group("pos")) if marking_m else None,
        marking_negative=int(marking_m.group("neg")) if marking_m else None,
        total_questions=int(total_m.group("total")) if total_m else None,
    )
