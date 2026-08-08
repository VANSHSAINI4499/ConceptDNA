"""Extraction Quality Report — shared logic for scripts/extraction_quality_report.py
(on-demand CLI) and workers/tasks.py's extract_upload (automatic, every job).

Answers "how much of the real paper did we actually get, and where did it go
wrong" without guessing: expected question count comes from the paper's own
printed instructions page when present (e.g. "Test Booklet contains 180
multiple choice questions"), falling back to the highest source_question_number
actually seen. Missing numbers, zero-yield pages, match_following structural
gaps, diagram/crop coverage, and low-confidence questions are all computed
directly from stored data plus the source PDF — read-only, never modifies
anything.
"""

import re
import uuid

from sqlalchemy.orm import Session

from app.ai_pipeline import renderer
from app.core import storage
from app.questions.ingestion_models import ExtractionJob, Upload
from app.questions.models import Question

LOW_CONFIDENCE_THRESHOLD = 0.7

DECLARED_COUNT_RE = re.compile(
    r"contains\s+(\d+)\s+multiple\s+choice\s+questions", re.IGNORECASE
)


def _expected_count(pdf_bytes: bytes, fallback_max: int) -> tuple[int, str]:
    """Prefers the paper's own declared count (printed on its instructions
    page) over inference — a paper says what it contains; guessing from
    extracted data alone just re-measures our own blind spot."""
    try:
        text = renderer.extract_text_layer(pdf_bytes, 1)
    except Exception:
        text = ""
    match = DECLARED_COUNT_RE.search(text)
    if match:
        return int(match.group(1)), "declared on instructions page"
    return fallback_max, "inferred from highest extracted question number (no declared count found)"


def _contiguous_ranges(numbers: list[int]) -> list[tuple[int, int]]:
    if not numbers:
        return []
    ranges = []
    start = prev = numbers[0]
    for n in numbers[1:]:
        if n == prev + 1:
            prev = n
            continue
        ranges.append((start, prev))
        start = prev = n
    ranges.append((start, prev))
    return ranges


def _type_counts(questions) -> dict:
    counts: dict[str, int] = {}
    for q in questions:
        counts[q.question_type] = counts.get(q.question_type, 0) + 1
    return counts


def build_report(db: Session, upload_id: uuid.UUID, pdf_bytes: bytes | None = None) -> dict:
    """Read-only. Computes everything derivable from stored data + the
    source PDF as of right now — no run-specific counters (pages_processed,
    retry_count, suspicious_pages_*) since those only exist during an actual
    extract_upload run; that caller merges its own counters into this dict's
    result rather than this function trying to reconstruct them after the
    fact.

    pdf_bytes: pass this in when the caller already has the PDF in memory
    (extract_upload does, right after rendering it) to skip a second,
    redundant full-file fetch from storage. The standalone CLI report script
    has no such bytes on hand and omits it, so this function fetches for
    itself exactly as before — this parameter only ever saves work, never
    changes the result.
    """
    upload = db.get(Upload, upload_id)
    if upload is None:
        raise ValueError(f"No such upload: {upload_id}")

    questions = db.query(Question).filter_by(upload_id=upload_id).all()
    extracted_numbers = sorted(
        q.source_question_number for q in questions if q.source_question_number is not None
    )
    fallback_max = extracted_numbers[-1] if extracted_numbers else 0

    if pdf_bytes is None:
        pdf_bytes = storage.get_bytes(upload.r2_key)
    expected_count, expected_source = _expected_count(pdf_bytes, fallback_max)

    extracted_count = len(extracted_numbers)
    coverage_pct = round(100 * extracted_count / expected_count, 1) if expected_count else 0.0
    missing_numbers = sorted(set(range(1, expected_count + 1)) - set(extracted_numbers))
    missing_ranges = _contiguous_ranges(missing_numbers)

    # Pages that produced literally nothing. Page 1 of a NEET paper is
    # *usually* the instructions/cover page (see MS-02 sample) — expected to
    # be question-free, so normally excluded from "needs retry" rather than
    # flagged. But that's a heuristic about typical paper layout, not a
    # guarantee: a real upload (AITS-05_DROPPER_Set-01, 2026-08-08) had 8
    # genuine questions on page 1, and its extraction_jobs history shows page
    # 1 actually failed (RemoteProtocolError) on the original run — those 8
    # questions were silently excluded from every retry-needed list forever,
    # because "lowest-numbered zero-yield page" is indistinguishable from "a
    # real cover page" using DB state alone. The fix: only treat the
    # lowest-numbered zero-yield page as an assumed cover page if it was
    # NEVER recorded as a hard failure in this upload's own extraction
    # history — a page that genuinely errored stays flagged regardless of
    # its position.
    pages_with_questions = {q.source_page_number for q in questions if q.source_page_number}
    all_pages = set(range(1, (upload.page_count or 0) + 1))
    zero_yield_pages = sorted(all_pages - pages_with_questions)

    ever_failed_pages: set[int] = set()
    for job in db.query(ExtractionJob).filter_by(upload_id=upload_id).all():
        for entry in job.failed_pages or []:
            page_number = entry.get("page_number")
            if page_number is not None:
                ever_failed_pages.add(page_number)

    cover_page_candidate = min(all_pages) if all_pages else None
    cover_page_guess = (
        cover_page_candidate
        if cover_page_candidate is not None and cover_page_candidate not in ever_failed_pages
        else None
    )
    pages_with_extraction_failures = [p for p in zero_yield_pages if p != cover_page_guess]

    # Table (match_following) structural completeness — the prompt's own
    # contract is {"list_i": {...}, "list_ii": {...}}; anything else is a
    # schema drift the classifier/UI can't read. Same check now enforced
    # live in app/ai_pipeline/extractor.py's _validate_question_structure —
    # this stays here too so a report against older data still surfaces it.
    table_failures = []
    for q in questions:
        if q.question_type != "match_following":
            continue
        sd = (q.extra or {}).get("structured_data", {})
        list_i, list_ii = sd.get("list_i"), sd.get("list_ii")
        if not list_i or not list_ii:
            table_failures.append(
                {"question_number": q.source_question_number, "structured_data_keys": list(sd.keys())}
            )

    # Diagram/crop coverage — has_figure=true with no confident per-question
    # crop (crop_source missing or "full_page") means the figure is present
    # only inside the whole-page image, not isolated for review.
    diagram_failures = []
    for q in questions:
        extra = q.extra or {}
        if extra.get("has_figure") and extra.get("crop_source") in (None, "full_page"):
            diagram_failures.append(
                {"question_number": q.source_question_number, "crop_source": extra.get("crop_source")}
            )

    # OCR/content failures — confidence already reflects the model's own
    # doubt (collapsed spacing, blur, overlap); surfacing the low end directly
    # rather than re-deriving it.
    low_confidence = []
    for q in questions:
        c = q.confidence_score or 0.0
        if c < LOW_CONFIDENCE_THRESHOLD:
            low_confidence.append(
                {
                    "question_number": q.source_question_number,
                    "confidence": c,
                    "reasons": (q.extra or {}).get("confidence_reasons", []),
                }
            )
    low_confidence.sort(key=lambda r: r["confidence"])

    # Retry candidates: any page that yielded nothing (excluding the cover)
    # is the single highest-value retry target — a page can return a
    # validly-parsed but empty result without raising, so nothing upstream
    # notices without this report (now also caught live, see extractor.py's
    # ExtractionQualityError).
    needs_retry_pages = pages_with_extraction_failures

    return {
        "upload_id": str(upload_id),
        "filename": upload.filename,
        "page_count": upload.page_count,
        "expected_question_count": expected_count,
        "expected_count_source": expected_source,
        "extracted_question_count": extracted_count,
        "coverage_pct": coverage_pct,
        "missing_question_numbers": missing_numbers,
        "missing_ranges": [f"{a}-{b}" if a != b else str(a) for a, b in missing_ranges],
        "pages_with_extraction_failures": pages_with_extraction_failures,
        "cover_page_excluded": cover_page_guess,
        "table_extraction_failures": table_failures,
        "diagram_extraction_failures": diagram_failures,
        "low_confidence_questions": low_confidence,
        "needs_retry_pages": needs_retry_pages,
        "question_type_distribution": _type_counts(questions),
    }
