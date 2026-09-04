"""Deterministic filename parsing (QUESTION-BANK-PIPELINE-PLAN.md §7 Phase 4
file pairing). `test_code` is confirmed, live, NOT present anywhere in either
fixture PDF's text content — it exists only in the filename. Everything else
this module extracts also happens to be recoverable from the PDF body (see
metadata_parser.py) and is used here only as a pairing/cross-check signal,
never as the sole source of truth for a value the PDF itself states.
"""

import re
from dataclasses import dataclass

# e.g. "MS-01_14-Jun-2026_Weekday_11th_Ph-2_Code_466_Questions.pdf"
#      "MS-01_14-Jun-2026_Weekday_11th_Ph-2_Code_466_Answer Key & Solutions.pdf"
FILENAME_RE = re.compile(
    r"^(?P<series>[A-Za-z]+-\d+)_"
    r"(?P<date_raw>\d{1,2}-[A-Za-z]{3}-\d{4})_"
    r"(?P<day_type>[A-Za-z]+)_"
    r"(?P<standard_raw>[A-Za-z0-9]+)_"
    r"Ph-(?P<phase>\d+)_"
    r"Code_(?P<code>\d+)_"
    r"(?P<doc_label>.+?)\.pdf$",
    re.IGNORECASE,
)

DOC_LABEL_TO_TYPE = {
    "questions": "question_paper",
    "answer key & solutions": "answer_key_solutions",
    "answer key and solutions": "answer_key_solutions",
}


@dataclass(frozen=True)
class FilenameMetadata:
    series: str
    date_raw: str  # as printed, e.g. "14-Jun-2026" — normalization is Phase 5
    day_type: str
    standard_raw: str  # as printed, e.g. "11th" — normalization is Phase 5
    phase: str
    code: str
    document_type_hint: str | None  # from the filename only; content-sniffed value wins (pairing.py)
    matched: bool


def parse_filename(filename: str) -> FilenameMetadata:
    """Never raises on an unrecognized filename — returns matched=False so
    the caller can fall back to PAIRING_REVIEW_REQUIRED rather than guess.
    """
    m = FILENAME_RE.match(filename)
    if not m:
        return FilenameMetadata("", "", "", "", "", "", None, matched=False)
    doc_label = m.group("doc_label").strip().lower()
    return FilenameMetadata(
        series=m.group("series"),
        date_raw=m.group("date_raw"),
        day_type=m.group("day_type"),
        standard_raw=m.group("standard_raw"),
        phase=m.group("phase"),
        code=m.group("code"),
        document_type_hint=DOC_LABEL_TO_TYPE.get(doc_label),
        matched=True,
    )
