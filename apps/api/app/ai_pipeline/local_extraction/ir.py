"""The Canonical Intermediate Representation (LOCAL_EXTRACTION_PIPELINE.md
§2) — defined first because every processor (OCR, layout, table, formula,
image, segmentation, mapping, classification, validation) reads and writes
this shape. This is what makes the pipeline testable without real PDFs
(fake a `Document` directly) and swappable later (a different OCR/layout
engine only needs to produce the same `Block`/`Page` shapes).

Kept separate from app/ai_pipeline/schemas.py (the Gemini wire-format
schemas) on purpose — those are Gemini's structured-output contract, these
are this pipeline's own internal contract. The persistence step
(local_extraction/persist.py, a later phase) is what translates a finished
`ParsedQuestion` into the existing Question/Option ORM rows — no duplicate
DB columns, just a different producer of the same destination shape.
"""

from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field

BlockType = Literal[
    "text", "title", "option", "table", "formula", "image", "header", "footer", "page_number",
]
PageSource = Literal["embedded_text", "scanned", "mixed"]


class ExtractionErrorType(str, Enum):
    MISSING_QUESTION_NUMBER = "MISSING_QUESTION_NUMBER"
    DUPLICATE_QUESTION_NUMBER = "DUPLICATE_QUESTION_NUMBER"
    MISSING_STEM = "MISSING_STEM"
    MISSING_OPTIONS = "MISSING_OPTIONS"
    INVALID_OPTION_COUNT = "INVALID_OPTION_COUNT"
    DUPLICATE_OPTIONS = "DUPLICATE_OPTIONS"
    MISSING_CORRECT_ANSWER = "MISSING_CORRECT_ANSWER"
    ANSWER_MAPPING_FAILED = "ANSWER_MAPPING_FAILED"
    ANSWER_SOLUTION_CONFLICT = "ANSWER_SOLUTION_CONFLICT"
    FORMULA_RECOGNITION_FAILED = "FORMULA_RECOGNITION_FAILED"
    TABLE_RECOGNITION_FAILED = "TABLE_RECOGNITION_FAILED"
    IMAGE_EXTRACTION_FAILED = "IMAGE_EXTRACTION_FAILED"
    LOW_OCR_CONFIDENCE = "LOW_OCR_CONFIDENCE"
    LOW_CLASSIFICATION_CONFIDENCE = "LOW_CLASSIFICATION_CONFIDENCE"
    PAGE_PROCESSING_FAILED = "PAGE_PROCESSING_FAILED"
    NEAR_DUPLICATE_QUESTION = "NEAR_DUPLICATE_QUESTION"


class ExtractionError(BaseModel):
    error_type: ExtractionErrorType
    message: str
    page: int | None = None
    question_number: int | None = None
    severity: Literal["info", "warning", "error"] = "error"


class Block(BaseModel):
    id: str
    page: int
    bbox: tuple[float, float, float, float]
    type: BlockType
    reading_order: int
    confidence: float = Field(ge=0.0, le=1.0)


class TextBlock(Block):
    type: Literal["text", "title", "option", "header", "footer", "page_number"]
    text: str


class FormulaBlock(Block):
    type: Literal["formula"] = "formula"
    latex: str
    crop_ref: str | None = None


class TableBlock(Block):
    type: Literal["table"] = "table"
    rows: list[list[str]]
    html: str
    n_rows: int
    n_cols: int


class ImageBlock(Block):
    type: Literal["image"] = "image"
    asset_ref: str
    image_type: str = "diagram"
    ocr_text: str | None = None


class Page(BaseModel):
    page_number: int
    width: float
    height: float
    source: PageSource
    blocks: list[Block] = Field(default_factory=list)
    ocr_confidence: float | None = None
    layout_confidence: float | None = None
    errors: list[ExtractionError] = Field(default_factory=list)


class Document(BaseModel):
    job_id: str
    file_ref: str
    page_count: int
    pages: list[Page] = Field(default_factory=list)
    errors: list[ExtractionError] = Field(default_factory=list)


class Option(BaseModel):
    label: str
    text: str
    order: int
    bbox: tuple[float, float, float, float] | None = None


class ConfidenceBreakdown(BaseModel):
    text_confidence: float = Field(ge=0.0, le=1.0)
    formula_confidence: float = Field(ge=0.0, le=1.0, default=1.0)
    layout_confidence: float = Field(ge=0.0, le=1.0)
    option_confidence: float = Field(ge=0.0, le=1.0)
    mapping_confidence: float = Field(ge=0.0, le=1.0, default=1.0)
    classification_confidence: float = Field(ge=0.0, le=1.0, default=0.0)
    overall: float = Field(ge=0.0, le=1.0)


class ParsedQuestion(BaseModel):
    question_number: int
    stem: str
    stem_blocks: list[Block] = Field(default_factory=list)
    options: list[Option] = Field(default_factory=list)
    formulas: list[FormulaBlock] = Field(default_factory=list)
    tables: list[TableBlock] = Field(default_factory=list)
    images: list[ImageBlock] = Field(default_factory=list)
    source_pages: list[int] = Field(default_factory=list)
    confidence: ConfidenceBreakdown | None = None
    errors: list[ExtractionError] = Field(default_factory=list)


class AnswerKeyEntry(BaseModel):
    question_number: int
    correct_answer: str
    raw_line: str
    page: int
    confidence: float = Field(ge=0.0, le=1.0, default=1.0)
