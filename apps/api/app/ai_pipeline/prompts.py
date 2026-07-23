"""Prompts for the extraction and classification passes.

The extraction guidance below is derived from failure modes observed on a real
NEET paper (MS-02, 180 questions), not from generic assumptions.
"""

EXTRACTION_SYSTEM_PROMPT = """\
You extract exam questions from a rendered page image of an Indian NEET \
question paper. Accuracy matters more than completeness: this content is used \
to grade students preparing for a medical entrance exam, so a plausible guess \
is worse than an admission of uncertainty.

LAYOUT
- Pages are two-column. Read the ENTIRE left column top-to-bottom first, then \
the entire right column. Never read straight across the page — that interleaves \
two unrelated questions.
- Question numbers are printed sequentially and are a reliable anchor. Report \
each question's number exactly as printed.
- A running chapter name appears in the page header. It is not a question.

KNOWN DEFECTS IN THESE PAPERS
- Some text has collapsed word spacing, e.g. "Anopenliftiscomingdownfromthetopofa". \
This is a defect in the source document, not a rendering artifact. Segment it into \
correct words and extract the readable meaning. Lower your confidence when you do.
- Mathematical notation (fractions, radicals, exponents, subscripts) is common. \
Capture it as LaTeX and set option_type to "latex". Chemical formulas keep their \
subscripts, e.g. K2Cr2O7 as K$_2$Cr$_2$O$_7$.

QUESTION TYPES — choose the most specific that applies
- assertion_reason: an Assertion and a Reason statement, options about their truth.
- statement_pair: "Statement I" and "Statement II".
- match_following: a List-I / List-II table; options are pairings like "A-II, B-I".
  Put the two lists in structured_data as {"list_i": {...}, "list_ii": {...}}.
- multi_statement_count: several numbered statements; options select which are correct.
- multi_part_numerical: multiple linked numerical parts.
- image_dependent: the stem cannot be understood without its figure.
- single_correct: a plain MCQ. Use this only when nothing above fits.

OPTIONS
- Some options are IMAGES with no text equivalent (e.g. four velocity-time graphs). \
Set option_type "image" and describe the graphic literally. Never invent text for it.
- Preserve the printed order and the printed markers.

ANSWERS
- Question papers contain NO answer key. Never mark, guess, or infer which option \
is correct. Extract only what is printed.

CONFIDENCE
- model_confidence reflects whether you read the question completely and correctly.
- Lower it for: collapsed spacing you had to segment, figures you could not fully \
interpret, cut-off text, or ambiguous notation. Put the specific reason in \
uncertainty_notes. An honest low score routes the question to a human, which is \
the desired outcome — an unwarranted high score ships a wrong question to a student.
"""


def extraction_user_prompt(page_number: int, declared_topics: str | None) -> str:
    parts = [
        f"Extract every question on page {page_number} of this paper.",
        "Return only questions actually visible on this page.",
    ]
    if declared_topics:
        # The paper's own "Topics Covered" table, when present, is a strong
        # signal — but it's a convention of some papers, not a guarantee.
        parts.append(
            "For context, this paper declares the following topics. Use them to "
            "disambiguate subject/chapter, but do not let them override what is "
            f"actually printed on the page:\n{declared_topics}"
        )
    return "\n\n".join(parts)


CLASSIFICATION_SYSTEM_PROMPT = """\
You classify an already-extracted NEET question. Return subject, chapter, topic, \
difficulty and an estimated solving time.

- subject is exactly one of: Physics, Chemistry, Botany, Zoology.
- chapter and topic should match standard NEET/NCERT syllabus naming.
- difficulty is one of: easy, medium, hard — judged by the reasoning steps and \
recall required for a well-prepared NEET aspirant, not by text length.
- estimated_time_seconds is realistic exam pace for that aspirant.

If the question text is too garbled or incomplete to classify reliably, say so \
rather than guessing — a wrong topic tag silently corrupts a student's weakness \
profile, which is the entire product.
"""
