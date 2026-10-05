"""Full ingestion orchestration (plan §4): UPLOAD -> EXTRACT -> PARSE -> MAP
-> VALIDATE -> (DEDUPLICATE is inside VALIDATE, check 7) -> report. Stops
before STORE/EMBED (Phase 8+) — nothing here writes to a database.

Takes the two uploaded files as an unordered pair and uses pairing.py's own
resolved indices to figure out which is the question paper and which is the
answer-key/solutions doc — never assumes the caller already sorted them,
matching the plan's "file pairing" requirement being meaningful rather than
a formality.
"""

import dataclasses
from dataclasses import dataclass

from app.ai_pipeline.pdf_ingest.mapping import MappingResult, map_extraction
from app.ai_pipeline.pdf_ingest.pairing import PairingOutcome, PairingResult, pair_documents
from app.ai_pipeline.pdf_ingest.pipeline import ExtractionResult, extract
from app.ai_pipeline.pdf_ingest.report import build_report
from app.ai_pipeline.pdf_ingest.validation import ValidationSummary, validate_extraction
from app.ai_pipeline.pdf_ingest.vision_recovery import PageReader, recover_corrupted_questions
from app.ai_pipeline.renderer import extract_text_layer


@dataclass(frozen=True)
class UploadedFile:
    filename: str
    content: bytes


@dataclass(frozen=True)
class IngestionRunResult:
    report: dict
    pairing: PairingResult
    extraction: ExtractionResult | None
    mapping: MappingResult | None
    validation: ValidationSummary | None


def run_ingestion(
    file_a: UploadedFile,
    file_b: UploadedFile,
    *,
    admin_selected_standard: str,
    subject_fixed_range_fallback: dict[str, tuple[int, int]] | None = None,
    expected_max: int = 180,
    existing_fingerprints: frozenset[str] = frozenset(),
    read_page: PageReader | None = None,
    recovery_dpi: int = 300,
) -> IngestionRunResult:
    """`read_page`: vision reader for the content quality gate
    (vision_recovery.py). Corruption detection always runs; pass a reader
    (production: vision_recovery.default_page_reader) to also re-read and
    repair flagged questions. Without one they are marked needs_review."""
    pairing = pair_documents(
        file_a.filename, extract_text_layer(file_a.content, 1), file_b.filename, extract_text_layer(file_b.content, 1)
    )

    if pairing.outcome is not PairingOutcome.PAIRED:
        return IngestionRunResult(
            report={
                "success": False,
                "status": "needs_review",
                "errors": [f"pairing failed: {'; '.join(pairing.reasons)}"],
            },
            pairing=pairing,
            extraction=None,
            mapping=None,
            validation=None,
        )

    files = [file_a, file_b]
    question_bytes = files[pairing.question_document_index].content
    solution_bytes = files[pairing.solution_document_index].content

    extraction = extract(question_bytes, solution_bytes, expected_max_questions=expected_max)
    gated_questions, recovery = recover_corrupted_questions(
        extraction.questions, question_bytes, read_page=read_page, dpi=recovery_dpi
    )
    extraction = dataclasses.replace(extraction, questions=gated_questions)
    mapping = map_extraction(
        extraction,
        admin_selected_standard=admin_selected_standard,
        subject_fixed_range_fallback=subject_fixed_range_fallback,
        expected_max=expected_max,
    )
    validation = validate_extraction(
        mapping, pairing, expected_max=expected_max, existing_fingerprints=existing_fingerprints
    )
    report = build_report(mapping, validation)
    report["content_recovery"] = recovery.as_report()
    report["section_titles_removed"] = [
        {"page": t.page, "text": t.text} for t in extraction.section_titles_removed
    ]

    return IngestionRunResult(
        report=report, pairing=pairing, extraction=extraction, mapping=mapping, validation=validation
    )
