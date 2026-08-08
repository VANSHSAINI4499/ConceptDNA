"""Structured-output contract for vision extraction.

These are the shapes the multimodal model must return. They deliberately do
NOT include `is_correct`: a question paper carries no answer key (verified on
the sample paper — it ends at Q180 with no key section), and inferring one
with a model is out of the question for a high-stakes medical entrance exam.
The correct option is supplied by an Admin during review.
"""

from typing import Literal

from pydantic import BaseModel, Field

QuestionType = Literal[
    "single_correct",
    "assertion_reason",
    "statement_pair",
    "match_following",
    "multi_statement_count",
    "multi_part_numerical",
    "image_dependent",
]

OptionType = Literal["text", "image", "latex"]


class ExtractedOption(BaseModel):
    order_index: int = Field(description="0-based position as printed, top-left to bottom-right.")
    label: str = Field(description="Printed marker, e.g. '(1)', '(2)'.")
    option_type: OptionType = Field(
        description=(
            "'image' when the option is a diagram/graph with no text equivalent "
            "(these exist — some options are velocity-time graphs). 'latex' when "
            "it contains mathematical notation such as fractions, radicals or "
            "exponents. 'text' otherwise."
        )
    )
    content: str = Field(
        description=(
            "Option text. For 'latex', valid LaTeX. For 'image', a short literal "
            "description of what the graphic shows — never invent a text value "
            "for a graphic that has none."
        )
    )


class ExtractedQuestion(BaseModel):
    source_question_number: int = Field(description="The question number as printed on the paper.")
    question_type: QuestionType
    stem_text: str = Field(description="Full question text, excluding the options.")
    options: list[ExtractedOption]
    has_figure: bool = Field(
        default=False,
        description="True if the question stem depends on a diagram, graph or table.",
    )
    # Type-specific structure that doesn't fit stem+options (e.g. match_following
    # List-I/List-II pairs, assertion/reason parts). Kept free-form on purpose:
    # over-constraining this is how structure gets silently flattened.
    structured_data: dict = Field(default_factory=dict)
    model_confidence: float = Field(
        ge=0.0, le=1.0,
        description=(
            "The model's own confidence that this question was read completely "
            "and correctly. Lower it when text is ambiguous, spacing is collapsed, "
            "or a figure could not be fully interpreted."
        ),
    )
    uncertainty_notes: str = Field(
        default="",
        description="What specifically was unclear, if anything. Shown to the reviewing Admin.",
    )


class PageExtraction(BaseModel):
    """Everything found on one rendered page."""

    questions: list[ExtractedQuestion] = Field(default_factory=list)
    # A question can start on one page and finish on the next; the reviewer
    # needs to know rather than silently receiving a truncated stem.
    continues_from_previous_page: bool = False
    continues_onto_next_page: bool = False


Subject = Literal["Physics", "Chemistry", "Botany", "Zoology"]
Difficulty = Literal["easy", "medium", "hard"]


class QuestionClassification(BaseModel):
    """Structured output for the classification pass.

    Deliberately limited to subject/chapter/topic/difficulty/estimated time —
    exactly what Architecture.md's data-flow section and PRD.md's ingestion
    flow document, nothing more (no subtopic, Bloom's taxonomy, cognitive
    level, etc. — see Memory.md for that scope discussion).
    """

    subject: Subject
    chapter: str = Field(description="Standard NEET/NCERT chapter naming.")
    topic: str = Field(description="Standard NEET/NCERT topic naming, within the chapter.")
    difficulty: Difficulty = Field(
        description="Judged by reasoning steps and recall required for a well-prepared NEET aspirant, not text length."
    )
    # ge=1, not gt=0: Gemini's Developer-API schema converter rejects
    # exclusiveMinimum (what `gt` produces) — verified empirically, same
    # family of restriction as extraction's additionalProperties issue.
    # ge/le (inclusive bounds, used by model_confidence below) are fine.
    estimated_time_seconds: int = Field(ge=1, description="Realistic exam pace for a well-prepared NEET aspirant.")
    model_confidence: float = Field(
        ge=0.0, le=1.0,
        description="Self-reported confidence the classification is correct and complete.",
    )
    uncertainty_notes: str = Field(
        default="",
        description="What specifically was unclear, if anything. Shown to the reviewing Admin.",
    )


class QuestionValidationResult(BaseModel):
    """Structured output for the validation pass — a second look at an
    already-extracted, already-classified question against its own stored
    crop image. One combined call covers all three validation dimensions
    (question/classification/diagram) since they all need the same context;
    splitting into three calls would triple cost for no real benefit.

    No `dict` fields, `ge`/`le` not `gt`/`lt` — same Gemini Developer-API
    schema restrictions already documented for the other two AI stages.
    """

    # --- Question validation ---
    is_complete: bool = Field(description="The stem and all options are fully present, nothing cut off.")
    all_options_present: bool = Field(description="Every option printed in the image was actually extracted.")
    missing_text_detected: bool = Field(description="True if any part of the printed text appears missing.")
    numbering_correct: bool = Field(description="The question number matches what's printed in the image.")
    text_matches_image: bool = Field(description="The extracted stem/options text matches what the image shows.")
    question_notes: str = Field(default="", description="Specifics on any question-validation problem found.")

    # --- Classification validation ---
    subject_correct: bool = Field(description="The assigned subject matches the question's actual content.")
    chapter_correct: bool = Field(description="The assigned chapter matches the question's actual content.")
    topic_correct: bool = Field(description="The assigned topic matches the question's actual content.")
    difficulty_reasonable: bool = Field(
        description="The difficulty rating is plausible for a well-prepared NEET aspirant."
    )
    estimated_time_reasonable: bool = Field(description="The estimated solving time is a realistic exam pace.")
    classification_notes: str = Field(default="", description="Specifics on any classification problem found.")

    # --- Diagram validation ---
    references_figure: bool = Field(description="The question stem or an option depends on a diagram/graph/table.")
    figure_attached: bool = Field(
        description="If a figure is referenced, the stored crop actually includes it. True (N/A) if no figure is referenced."
    )
    crop_contains_correct_figure: bool = Field(
        description="If a figure is referenced, the crop shows the RIGHT figure for this question, not a wrong or unrelated one. True (N/A) if no figure is referenced."
    )
    diagram_notes: str = Field(default="", description="Specifics on any diagram problem found.")

    model_confidence: float = Field(
        ge=0.0, le=1.0,
        description="Self-reported confidence that this validation pass itself is correct and complete.",
    )


class AnswerKeyResult(BaseModel):
    """Structured output for the answer-key-generation pass — the source
    paper carries no answer key, so this is the model actually SOLVING the
    question (not checking existing work, unlike validation/classification).
    No `dict` fields, `ge`/`le` not `gt`/`lt` — same Gemini Developer-API
    schema restrictions as the other three stages.
    """

    correct_option_order_index: int = Field(
        ge=0, description="0-based order_index of the correct option, matching the printed options exactly."
    )
    is_ambiguous: bool = Field(
        default=False,
        description=(
            "True if more than one option looks defensible, the question is genuinely unsolvable from what's "
            "visible, or the reasoning required real doubt-inducing judgment calls. An honest True here is worth "
            "more than a confident guess — it routes the question to a human instead of shipping a wrong key."
        ),
    )
    explanation: str = Field(description="Short, student-facing explanation of why this option is correct.")
    reasoning: str = Field(
        default="", description="The fuller derivation/working — admin-facing, can be longer than explanation."
    )
    model_confidence: float = Field(
        ge=0.0, le=1.0,
        description="Self-reported confidence that the identified option is actually correct.",
    )


class IndexedClassification(BaseModel):
    """One question's classification within a batch request, tagged with
    its position in the batch — see classify_questions_batch
    (app/ai_pipeline/classifier.py) for why this is required rather than
    trusting response-list order to match input order."""

    question_index: int = Field(
        ge=0, description="0-based position of this question within the batch, matching the input order exactly."
    )
    classification: QuestionClassification


class BatchClassificationResult(BaseModel):
    """Structured output for a batched classification call — N independent
    classifications in one request. Deliberately reuses QuestionClassification
    verbatim (see IndexedClassification) rather than a separate flat schema,
    so a batch item and a single-question item are structurally identical
    except for the added index."""

    items: list[IndexedClassification]


class UnifiedAIResult(BaseModel):
    """Structured output for the unified AI-processing pass — one call that
    classifies, solves, and self-validates an already-extracted question in
    a single request, instead of three separate calls each re-sending the
    same crop image and re-walking the model-fallback chain independently.

    Deliberately composes the three EXISTING per-stage schemas verbatim as
    nested fields rather than inventing a new flat schema: this is what
    makes "contains everything currently produced by Classification +
    Answer Key + Validation, no fields removed" true by construction, and
    each nested model's own `model_confidence` gives four independent
    confidence values (this + extraction_confidence, already on Question)
    for free — no new confidence field needed here. None of the three
    nested models use `dict` fields or `gt`/`lt` bounds, so nesting them
    doesn't reintroduce either of the Gemini structured-output restrictions
    already worked around per-stage (`additionalProperties`,
    `exclusiveMinimum`).
    """

    classification: QuestionClassification
    answer_key: AnswerKeyResult
    self_validation: QuestionValidationResult
