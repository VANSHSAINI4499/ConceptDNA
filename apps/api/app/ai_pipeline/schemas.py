"""Structured-output contract for vision extraction.

These are the shapes the multimodal model must return. They deliberately do
NOT include `is_correct`: a question paper carries no answer key (verified on
the sample paper — it ends at Q180 with no key section), and inferring one
with a model is out of the question for a high-stakes medical entrance exam.
The correct option is supplied by an Admin during review.
"""

from typing import Literal

from pydantic import BaseModel, Field, model_validator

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


class ExtractedExplanation(BaseModel):
    """One question's worked solution, read from a solutions/answer-key page
    image — the vision-recovery fallback for when the PDF's text layer is
    symbol-font/PUA-corrupted (see validation.py's "queued for vision
    recovery (4b-ii)" reason). Deliberately mirrors ExtractedQuestion's
    model_confidence/uncertainty_notes shape."""

    question_number: int = Field(description="The question number this explanation is for, as printed.")
    explanation_text: str = Field(description="The full worked-solution text for this question.")
    model_confidence: float = Field(
        ge=0.0, le=1.0,
        description="Self-reported confidence the explanation was read completely and correctly.",
    )
    uncertainty_notes: str = Field(default="", description="What specifically was unclear, if anything.")


class SolutionPageExtraction(BaseModel):
    """Every explanation found on one rendered solutions-PDF page."""

    explanations: list[ExtractedExplanation] = Field(default_factory=list)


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


class SolverResult(BaseModel):
    """Structured output for the independent-solver pass — see Memory.md's
    verification-architecture entry for why this exists as a SEPARATE call
    from answer-key generation: the model here is never shown the existing
    answer_key/reasoning/explanation at all (the calling function's own
    signature has no parameter for them), so there is nothing to rubber-
    stamp. This is a genuine from-scratch re-derivation, not a check of
    someone else's work — same solving posture as AnswerKeyResult, but used
    for independent cross-verification rather than as the trusted key
    itself.
    """

    derived_answer: str = Field(
        description="The final answer this solve arrives at, in the same notation style as the printed options "
        "(e.g. matching LaTeX for a formula, or the bare value for a numeric answer)."
    )
    selected_option_order_index: int = Field(
        ge=0, description="0-based order_index of the option that matches derived_answer, matching printed order."
    )
    reasoning: str = Field(description="The derivation/working that leads to derived_answer.")
    confidence: float = Field(ge=0.0, le=1.0, description="Self-reported confidence in this independent solve.")
    status: Literal["SOLVED", "NEEDS_REVIEW"] = Field(
        description="NEEDS_REVIEW when the question cannot be confidently solved from what's visible — "
        "never force an answer in that case."
    )
    ambiguity_notes: str = Field(
        default="", description="Why this couldn't be confidently solved, when status is NEEDS_REVIEW."
    )


class VerifierResult(BaseModel):
    """Structured output for the independent AI-verifier pass — the second,
    separate model call that checks the solver's own work (and, when
    available, the deterministic symbolic-check result) rather than taking
    either on faith. Explicitly instructed not to rubber-stamp the solver —
    see VERIFIER_SYSTEM_PROMPT."""

    verdict: Literal["VERIFIED", "NEEDS_REVIEW", "FAILED"] = Field(
        description="FAILED means the question itself is broken/unanswerable (e.g. no option is actually "
        "correct, or the question is fundamentally malformed) — distinct from NEEDS_REVIEW, which means real "
        "human judgment is needed but the question itself is fine."
    )
    reasoning_valid: bool = Field(description="The solver's derivation is logically/mathematically sound.")
    answer_valid: bool = Field(description="The solver's derived_answer is actually correct for this question.")
    selected_option_valid: bool = Field(
        description="The solver's selected_option_order_index genuinely corresponds to derived_answer."
    )
    confidence: float = Field(ge=0.0, le=1.0, description="Self-reported confidence in THIS verification pass.")
    reason: str = Field(description="Specific reason for the verdict — required even when verdict is VERIFIED.")
    derived_answer: str = Field(
        description="This verifier's own independently-derived answer — may differ from the solver's."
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


class GeneratedOption(BaseModel):
    """One option of an AI Question Studio-generated question. Always
    text — image/latex options aren't generated (nothing to crop a source
    image from; see admin/router.py's crop_option_image for why that's an
    admin-driven, source-image-dependent action for extracted questions)."""

    content: str
    is_correct: bool


class GeneratedQuestionDraft(BaseModel):
    """Structured output for AI Question Studio's generate step
    (ADMIN_PANEL_BUILD.md Phase 5). Deliberately single_correct only for
    this first version — the other question_types (assertion_reason,
    match_following, etc.) each need type-specific structured data
    (Question.extra) that a first generation pass doesn't attempt.
    """

    stem_text: str
    options: list[GeneratedOption]
    explanation: str = Field(description="Shown to the student on their result page once approved.")
    difficulty: Difficulty

    # Checked post-parse, not as a JSON-schema list-length constraint —
    # Gemini's Developer-API schema converter has already rejected other
    # constraint kinds (exclusiveMinimum, additionalProperties; see
    # QuestionClassification/UnifiedAIResult above), so exactly-4/
    # exactly-one-correct are enforced here instead of risking a similar
    # rejection for minItems/maxItems.
    @model_validator(mode="after")
    def _exactly_four_options_one_correct(self) -> "GeneratedQuestionDraft":
        if len(self.options) != 4:
            raise ValueError(f"Exactly 4 options required, got {len(self.options)}.")
        correct_count = sum(1 for o in self.options if o.is_correct)
        if correct_count != 1:
            raise ValueError(f"Exactly one option must be marked correct, got {correct_count}.")
        return self
