"""LOCAL_EXTRACTION_PIPELINE.md Phase 2 — the extraction-engine abstraction.

The two real Gemini vision call sites this build replaces are
`extractor.extract_page` (question-paper pages) and
`extractor.extract_solution_page` (the vision-recovery fallback for
symbol-font/PUA-corrupted solution pages — see docs/EXTRACTION_INVENTORY.md).
Both are wrapped here behind `DocumentExtractionEngine` so the Celery task
that needs a page read never imports `extractor` (or a local equivalent)
directly — it asks the factory below, which picks based on
`settings.document_extraction_engine`.

`GeminiExtractionEngine` is a thin, behavior-preserving wrapper: unchanged
call, unchanged return shape. `LocalExtractionEngine` is the new PaddleOCR/
PP-StructureV3/PP-FormulaNet path (Phases 3-9); it raises NotImplementedError
until those phases land.

Local classification (subject/chapter/difficulty) is a **separate** concern
(Phase 8, app/ai_pipeline/classifiers/) — it operates on an already-extracted
question regardless of which engine produced it, so it isn't part of this
extraction-engine interface.
"""

from typing import Protocol

from app.ai_pipeline.schemas import PageExtraction, SolutionPageExtraction
from app.core.config import get_settings


class DocumentExtractionEngine(Protocol):
    def extract_page(
        self, png_bytes: bytes, page_number: int, declared_topics: str | None = None,
        *, upload_id: str | None = None,
    ) -> tuple[PageExtraction, str]:
        """Read one question-paper page image into structured questions.
        Returns the extraction plus the model/engine name that produced it."""
        ...

    def extract_solution_page(
        self, png_bytes: bytes, page_number: int, *, upload_id: str | None = None,
    ) -> tuple[SolutionPageExtraction, str]:
        """Read one solutions-PDF page image into structured explanations."""
        ...


class GeminiExtractionEngine:
    """Unchanged behavior — delegates straight to the existing Gemini vision
    implementation. This is what every deployment uses today
    (`document_extraction_engine` defaults to "gemini")."""

    def extract_page(self, png_bytes, page_number, declared_topics=None, *, upload_id=None):
        from app.ai_pipeline.extractor import extract_page

        return extract_page(png_bytes, page_number, declared_topics, upload_id=upload_id)

    def extract_solution_page(self, png_bytes, page_number, *, upload_id=None):
        from app.ai_pipeline.extractor import extract_solution_page

        return extract_solution_page(png_bytes, page_number, upload_id=upload_id)


class LocalExtractionEngine:
    """PaddleOCR + PP-StructureV3 + PP-FormulaNet, no external AI API. Built
    out phase by phase (see docs/EXTRACTION_BUILD_LOG.md); raises until the
    relevant phase lands rather than silently falling back to Gemini — a
    misconfigured `document_extraction_engine=local` must fail loudly, never
    spend Gemini quota the admin didn't ask for."""

    def extract_page(self, png_bytes, page_number, declared_topics=None, *, upload_id=None):
        raise NotImplementedError(
            "LocalExtractionEngine.extract_page: local question-page extraction is not built yet "
            "(see docs/EXTRACTION_BUILD_LOG.md for current phase)."
        )

    def extract_solution_page(self, png_bytes, page_number, *, upload_id=None):
        raise NotImplementedError(
            "LocalExtractionEngine.extract_solution_page: local solution-page extraction is not "
            "built yet (see docs/EXTRACTION_BUILD_LOG.md for current phase)."
        )


def get_extraction_engine() -> DocumentExtractionEngine:
    engine = get_settings().document_extraction_engine
    if engine == "local":
        return LocalExtractionEngine()
    if engine == "gemini":
        return GeminiExtractionEngine()
    raise RuntimeError(f"Unknown document_extraction_engine {engine!r}; expected 'gemini' or 'local'.")
