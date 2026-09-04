"""File pairing (plan §7 Phase 4): identify two uploaded PDFs as the same
source paper using test code + date + standard + phase + filename prefix —
never exact filename matching alone. Low confidence -> PAIRING_REVIEW_REQUIRED,
never a silent pairing.
"""

from dataclasses import dataclass
from enum import Enum

from app.ai_pipeline.pdf_ingest.filename_metadata import FilenameMetadata, parse_filename

# Content-sniff signal: page 1 text containing this (case-insensitive) means
# "this PDF is the answer-key/solutions document" — corroborated against,
# never overridden by, the filename hint (a mislabeled filename must not
# silently mispair two unrelated documents).
ANSWER_KEY_MARKER = "answer key"


class PairingOutcome(str, Enum):
    PAIRED = "paired"
    PAIRING_REVIEW_REQUIRED = "pairing_review_required"


@dataclass(frozen=True)
class PairingResult:
    outcome: PairingOutcome
    confidence: float  # 0-1
    question_document_index: int | None  # index into the 2 input files, or None if unresolved
    solution_document_index: int | None
    reasons: list[str]  # always populated — why this confidence, not just the number


def _content_doc_type(first_page_text: str) -> str:
    return "answer_key_solutions" if ANSWER_KEY_MARKER in first_page_text.lower() else "question_paper"


def pair_documents(
    file_a_name: str,
    file_a_first_page_text: str,
    file_b_name: str,
    file_b_first_page_text: str,
) -> PairingResult:
    reasons: list[str] = []
    meta_a: FilenameMetadata = parse_filename(file_a_name)
    meta_b: FilenameMetadata = parse_filename(file_b_name)

    content_type_a = _content_doc_type(file_a_first_page_text)
    content_type_b = _content_doc_type(file_b_first_page_text)

    if not meta_a.matched or not meta_b.matched:
        reasons.append("one or both filenames did not match the expected naming convention")
        return PairingResult(PairingOutcome.PAIRING_REVIEW_REQUIRED, 0.0, None, None, reasons)

    # Same-source signals: code + date + standard + phase must all agree —
    # this is the actual "same paper" identity, not the filename as a whole.
    identity_fields = ("code", "date_raw", "standard_raw", "phase")
    mismatches = [f for f in identity_fields if getattr(meta_a, f) != getattr(meta_b, f)]
    if mismatches:
        reasons.append(f"filename identity fields disagree: {mismatches}")
        return PairingResult(PairingOutcome.PAIRING_REVIEW_REQUIRED, 0.0, None, None, reasons)

    if content_type_a == content_type_b:
        reasons.append(
            f"both documents content-sniffed as the same document_type ({content_type_a}) — "
            "cannot pair two of the same kind"
        )
        return PairingResult(PairingOutcome.PAIRING_REVIEW_REQUIRED, 0.2, None, None, reasons)

    # Filename hint corroboration is a confidence signal, not a requirement —
    # content sniffing is authoritative per document_type (plan: "not exact
    # filename matching alone").
    confidence = 0.7
    if meta_a.document_type_hint == content_type_a:
        confidence += 0.15
        reasons.append("file A filename hint agrees with content sniff")
    else:
        reasons.append("file A filename hint disagrees with (or lacks) content sniff — content sniff wins")
    if meta_b.document_type_hint == content_type_b:
        confidence += 0.15
        reasons.append("file B filename hint agrees with content sniff")
    else:
        reasons.append("file B filename hint disagrees with (or lacks) content sniff — content sniff wins")

    question_index = 0 if content_type_a == "question_paper" else 1
    solution_index = 1 - question_index

    outcome = PairingOutcome.PAIRED if confidence >= 0.85 else PairingOutcome.PAIRING_REVIEW_REQUIRED
    if outcome is PairingOutcome.PAIRING_REVIEW_REQUIRED:
        reasons.append(f"confidence {confidence:.2f} below the 0.85 auto-pair threshold")

    return PairingResult(
        outcome=outcome,
        confidence=min(confidence, 1.0),
        question_document_index=question_index if outcome is PairingOutcome.PAIRED else None,
        solution_document_index=solution_index if outcome is PairingOutcome.PAIRED else None,
        reasons=reasons,
    )
