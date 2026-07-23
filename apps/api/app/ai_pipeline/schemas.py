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
