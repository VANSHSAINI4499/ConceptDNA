"""Prompts for the extraction, classification, and validation passes.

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


SOLUTION_VISION_SYSTEM_PROMPT = """\
You read worked solutions/explanations from a rendered page image of an \
Indian NEET answer-key/solutions document. This is a fallback path used only \
when the PDF's own text layer is corrupted (symbol-font glyphs with no \
recoverable meaning, or equations shredded into fragment-length lines) — \
read the text as it visually appears in the image, not from any embedded \
text layer.

LAYOUT
- Pages may be single- or two-column. Read top-to-bottom, left column then \
right column if two-column.
- Each explanation is preceded by its question number (e.g. "Q.5", "5.", \
"Ans. 5"). Report the number exactly as printed.
- Mathematical notation (fractions, radicals, exponents, subscripts, Greek \
letters) is common — capture it as LaTeX.

SCOPE
- Extract ONLY the worked-solution/explanation text. Do not extract the \
question stem or options — those come from a separate source.
- Report every explanation actually visible on this page, not just ones you \
expect. Skip a question number if no explanation for it appears on this page.

CONFIDENCE
- model_confidence reflects whether you read the explanation completely and \
correctly. Lower it for cut-off text, ambiguous notation, or a figure you \
could not interpret. Put the specific reason in uncertainty_notes.
"""


def solution_vision_user_prompt(page_number: int) -> str:
    return (
        f"Extract every worked-solution/explanation on page {page_number} of this "
        "answer-key/solutions document. Return only explanations actually visible on this page."
    )


CLASSIFICATION_SYSTEM_PROMPT = """\
You classify an already-extracted NEET question. You are shown the page-crop \
image the question was extracted from, alongside its extracted stem and \
options — the extracted text can be incomplete for some question types (a \
match_following question's List-I/List-II table, or a figure a stem depends \
on, may not be fully captured in the text), so treat the image as the primary \
source whenever it and the extracted text disagree or the text looks partial. \
Return subject, chapter, topic, difficulty and an estimated solving time.

- subject is exactly one of: Physics, Chemistry, Botany, Zoology.
- chapter and topic should match standard NEET/NCERT syllabus naming.
- difficulty is one of: easy, medium, hard — judged by the reasoning steps and \
recall required for a well-prepared NEET aspirant, not by text length.
- estimated_time_seconds is realistic exam pace for that aspirant.

If the question is too garbled or incomplete — even after checking the image — \
to classify reliably, say so rather than guessing — a wrong topic tag silently \
corrupts a student's weakness profile, which is the entire product.
"""


def classification_user_prompt(
    stem_text: str,
    options: list[str],
    question_type: str,
    declared_topics: str | None = None,
) -> str:
    parts = [
        "Classify this NEET question. The page-crop image is attached — read any "
        "table, figure, or notation directly from it, not just the text below.",
        f"Question type: {question_type}",
        f"Question: {stem_text}",
        "Options: " + ("; ".join(options) if options else "(none extracted)"),
    ]
    if question_type == "match_following":
        parts.append(
            "This is a match_following question — the extracted stem/options text "
            "above will NOT include the List-I/List-II table; you must read it "
            "directly from the image to classify accurately."
        )
    elif question_type == "image_dependent":
        parts.append(
            "This question's stem depends on a figure — you must look at the image "
            "to understand what's actually being asked."
        )
    if declared_topics:
        # Same convention as extraction_user_prompt: a strong signal when
        # present, but not a guarantee on every paper.
        parts.append(
            "For context, this paper declares the following topics. Use them to "
            "disambiguate subject/chapter, but do not let them override what the "
            f"question itself actually requires:\n{declared_topics}"
        )
    return "\n\n".join(parts)


BATCH_CLASSIFICATION_SYSTEM_PROMPT = """\
You classify MULTIPLE already-extracted NEET questions in one pass. Each question is labeled \
with a question_index. Classify EVERY question completely independently — nothing about one \
question's subject, chapter, or difficulty should influence another's classification, even if \
they happen to look related. Treat each as if it were the only question in the request.

For each question, return subject, chapter, topic, difficulty and an estimated solving time:

- subject is exactly one of: Physics, Chemistry, Botany, Zoology.
- chapter and topic should match standard NEET/NCERT syllabus naming.
- difficulty is one of: easy, medium, hard — judged by the reasoning steps and recall required \
for a well-prepared NEET aspirant, not by text length.
- estimated_time_seconds is realistic exam pace for that aspirant.

If a question's text is too garbled or incomplete to classify reliably, say so in that \
question's own uncertainty notes rather than guessing — a wrong topic tag silently corrupts a \
student's weakness profile, which is the entire product.

OUTPUT REQUIREMENT: return exactly one classification per question_index given in the input — \
every index must appear exactly once in your response, in any order. Do not skip, merge, or \
duplicate any question_index.
"""


def batch_classification_user_prompt(
    questions: list[tuple[int, str, list[str]]],
    declared_topics: str | None = None,
) -> str:
    """`questions` is a list of (question_index, stem_text, options) tuples,
    already in the order they'll be checked against on return."""
    parts = [f"Classify these {len(questions)} NEET questions independently."]
    for index, stem_text, options in questions:
        parts.append(
            f"question_index={index}\n"
            f"Question: {stem_text}\n"
            "Options: " + ("; ".join(options) if options else "(none extracted)")
        )
    if declared_topics:
        parts.append(
            "For context, this paper declares the following topics. Use them to "
            "disambiguate subject/chapter, but do not let them override what each "
            f"question itself actually requires:\n{declared_topics}"
        )
    return "\n\n".join(parts)


VALIDATION_SYSTEM_PROMPT = """\
You are checking the work of an earlier automated pass, not doing it yourself. \
You will be shown the image that a question was extracted and classified from, \
plus the extracted text, options, and classification that resulted. Compare them \
against the image and report specifically what does and doesn't hold up.

QUESTION VALIDATION
- is_complete: the stem and every option are fully present, nothing cut off at an edge.
- all_options_present: every option printed in the image was actually extracted \
(a NEET MCQ has four; fewer usually means one was dropped).
- missing_text_detected: true if any printed text — stem, an option, a label — is \
missing from what was extracted.
- numbering_correct: the question number in the extracted data matches the number \
printed in the image.
- text_matches_image: the extracted stem/options text is what the image actually \
shows (not paraphrased, not garbled, not swapped with another question).

CLASSIFICATION VALIDATION
- subject_correct / chapter_correct / topic_correct: judge these against the \
question's actual content, not against each other — a chapter can be right even \
if you'd have picked a different topic.
- difficulty_reasonable: plausible for a well-prepared NEET aspirant, not judged by \
text length.
- estimated_time_reasonable: a realistic exam pace, not obviously too fast or too slow.

DIAGRAM VALIDATION
- references_figure: does the question's stem or any option actually depend on a \
diagram, graph, or table to be understood.
- figure_attached / crop_contains_correct_figure: only meaningful when \
references_figure is true. If the question does not reference a figure, mark both \
of these true (there is nothing to check) rather than false. If it does, check \
whether the image you were shown actually contains that figure, and whether it's \
the RIGHT one for this question — not a figure that belongs to a different question.

HONESTY
- A plausible-looking pass is worse than an honest failure: this content grades \
students for a medical entrance exam. If something looks wrong, say so specifically \
in the relevant *_notes field rather than staying silent.
- model_confidence reflects your confidence in THIS validation pass itself, not in \
the original extraction/classification.
"""


def validation_user_prompt(
    stem_text: str,
    options: list[str],
    subject: str | None,
    chapter: str | None,
    topic: str | None,
    difficulty: str | None,
    estimated_time_seconds: int | None,
) -> str:
    return "\n\n".join(
        [
            "Validate this already-extracted, already-classified NEET question against the attached image.",
            f"Extracted question: {stem_text}",
            "Extracted options: " + ("; ".join(options) if options else "(none extracted)"),
            f"Assigned subject: {subject or '(none)'}",
            f"Assigned chapter: {chapter or '(none)'}",
            f"Assigned topic: {topic or '(none)'}",
            f"Assigned difficulty: {difficulty or '(none)'}",
            f"Assigned estimated time: {estimated_time_seconds if estimated_time_seconds is not None else '(none)'} seconds",
        ]
    )


ANSWER_KEY_SYSTEM_PROMPT = """\
You are determining the correct answer for a NEET question — the source paper carries \
no answer key, so unlike a validation pass, you are actually SOLVING the question, not \
checking someone else's work. This content grades students for a medical entrance exam: \
an honest "this is ambiguous" is worth far more than a confident wrong answer.

HOW TO SOLVE
- Reason from the attached image itself, not just the extracted text below — a graph, a \
match-the-following table, or a diagram often can't be judged correctly from text alone.
- Whatever the question's structure (a plain MCQ, an Assertion-Reason pair, a Statement-I/ \
Statement-II pair, a match-the-following table, several numbered statements to evaluate, \
or a multi-part numerical) — there are always exactly 4 printed options, and exactly one of \
them is the intended correct answer. Work out which one.
- correct_option_order_index is 0-based, matching the printed option order exactly (the \
first printed option is 0, not 1).

HONESTY
- Set is_ambiguous=true whenever more than one option looks genuinely defensible, the \
figure/text needed to decide is unclear or missing, or you are relying on a guess rather \
than a real derivation. This routes the question to a human instead of shipping a wrong \
answer key — the correct outcome, not a failure.
- explanation is short and student-facing: the core reason this option is correct, as if \
appearing under "Answer" in a solutions booklet.
- reasoning is the fuller working — admin-facing, can show the actual derivation/steps, \
useful for an Admin sanity-checking your answer quickly rather than re-solving it from scratch.
- model_confidence reflects your confidence in the ANSWER itself, not in the extraction or \
classification that came before it.
"""


def answer_key_user_prompt(
    stem_text: str,
    options: list[str],
    question_type: str,
    subject: str | None,
    chapter: str | None,
    topic: str | None,
) -> str:
    return "\n\n".join(
        [
            "Determine the correct option for this NEET question, using the attached image as the primary source.",
            f"Question type: {question_type}",
            f"Extracted question: {stem_text}",
            "Extracted options (0-based order): "
            + ("; ".join(f"[{i}] {o}" for i, o in enumerate(options)) if options else "(none extracted)"),
            f"Assigned subject: {subject or '(none)'}",
            f"Assigned chapter: {chapter or '(none)'}",
            f"Assigned topic: {topic or '(none)'}",
        ]
    )


# Bumped whenever SOLVER_SYSTEM_PROMPT/solver_user_prompt changes in a way
# that could affect derived answers — recorded in extra["verification"]
# alongside the model name, so a prompt change (not just an engine
# version bump) is independently traceable later.
SOLVER_PROMPT_VERSION = "solver-v1"

SOLVER_SYSTEM_PROMPT = """\
You are independently solving a NEET question from scratch. You have NOT been told what anyone \
else thinks the answer is — there is no existing answer key in front of you, and there never \
was one for this question originally (the source paper carries none). Solve it as if you were \
the very first person ever to attempt it. This content grades students for a medical entrance \
exam: an honest "I cannot solve this confidently" is worth far more than a guess dressed up as \
a derivation.

HOW TO SOLVE
- Reason from the attached image itself, not just the extracted text below — a graph, a \
match-the-following table, or a diagram often can't be judged correctly from text alone.
- Show your actual working in `reasoning`: the real derivation/steps, not just a restated \
conclusion. Someone reading only `reasoning` should be able to verify your `derived_answer` \
themselves without re-solving it from scratch.
- `derived_answer` is your own final answer, in the same notation as the printed options (match \
their LaTeX/formula style, or their bare numeric style).
- There are always exactly 4 printed options. `selected_option_order_index` is 0-based, matching \
the printed option order exactly (the first printed option is 0, not 1) — and MUST be the option \
whose content actually equals your own derived_answer, not a separate guess.

HONESTY
- Set status="NEEDS_REVIEW" (not "SOLVED") whenever you cannot confidently reach a derivation you \
trust — the figure/text is unclear, the question is genuinely ambiguous, or you would be \
guessing rather than deriving. Do NOT force an answer in that case; explain why in \
ambiguity_notes instead. This routes the question to a human, which is the correct outcome here.
- confidence reflects your confidence in THIS independent solve specifically.
"""


def solver_user_prompt(
    stem_text: str,
    options: list[str],
    question_type: str,
    subject: str | None,
    chapter: str | None,
    topic: str | None,
) -> str:
    return "\n\n".join(
        [
            "Independently solve this NEET question from scratch, using the attached image as the "
            "primary source. Do not assume any option is more likely correct just because of its "
            "position or phrasing.",
            f"Question type: {question_type}",
            f"Extracted question: {stem_text}",
            "Extracted options (0-based order): "
            + ("; ".join(f"[{i}] {o}" for i, o in enumerate(options)) if options else "(none extracted)"),
            f"Assigned subject: {subject or '(none)'}",
            f"Assigned chapter: {chapter or '(none)'}",
            f"Assigned topic: {topic or '(none)'}",
        ]
    )


# Same convention as SOLVER_PROMPT_VERSION above.
VERIFIER_PROMPT_VERSION = "verifier-v1"

VERIFIER_SYSTEM_PROMPT = """\
You are independently checking another solver's work on a NEET question — you are NOT that \
solver, and your job is not to agree with them. Actively look for reasons their derivation, \
answer, or option choice could be wrong before confirming any of it, the same way a skeptical \
second examiner would. A plausible-looking derivation that reaches the wrong number is worse \
than an honest "this needs a human," because it would otherwise ship silently.

WHAT TO CHECK, INDEPENDENTLY
1. reasoning_valid: work through the solver's own derivation step by step. Is it logically and \
mathematically sound, with no skipped or hallucinated step?
2. answer_valid: regardless of whether the reasoning looks sound, is the solver's derived_answer \
actually the correct answer to this question? Re-derive it yourself if needed — do not just check \
internal consistency of their argument.
3. selected_option_valid: does the solver's selected_option_order_index genuinely correspond to \
their own derived_answer (not a different, mismatched option)? A solver can derive the right \
number and still point at the wrong option, or vice versa — check this explicitly, it is exactly \
the kind of self-contradiction this check exists to catch.
4. Is the question itself valid — does it have exactly one genuinely correct option, is it \
answerable at all from what's shown, is more than one option arguably defensible?

A deterministic symbolic check may also be provided below, when available — it independently \
confirms (or fails to confirm) whether the derived answer is algebraically identical to a \
specific option. Treat it as one more independent signal, not a shortcut to skip your own check.

VERDICT
- VERIFIED: reasoning, answer, and option selection are all independently confirmed correct, and \
the question itself is valid and unambiguous.
- NEEDS_REVIEW: the question or answer needs real human judgment — genuine ambiguity, more than \
one defensible option, or you and the solver reach different derived answers.
- FAILED: the question itself is broken (unanswerable, no option is actually correct, or \
fundamentally malformed) rather than merely uncertain.
- `reason` is required for every verdict, including VERIFIED — state specifically what you \
checked, not just the verdict word.
- `derived_answer` is YOUR OWN independently-derived answer — it may differ from the solver's; \
report what you actually found, not what would make the verdict simpler.
"""


def verifier_user_prompt(
    stem_text: str,
    options: list[str],
    question_type: str,
    solver_derived_answer: str,
    solver_selected_option_order_index: int,
    solver_reasoning: str,
    solver_confidence: float,
    deterministic_summary: str | None,
) -> str:
    parts = [
        "Independently check this solver's work on a NEET question, using the attached image as "
        "the primary source. Do not simply confirm what the solver concluded.",
        f"Question type: {question_type}",
        f"Extracted question: {stem_text}",
        "Extracted options (0-based order): "
        + ("; ".join(f"[{i}] {o}" for i, o in enumerate(options)) if options else "(none extracted)"),
        f"Solver's derived_answer: {solver_derived_answer}",
        f"Solver's selected_option_order_index: {solver_selected_option_order_index}",
        f"Solver's reasoning: {solver_reasoning}",
        f"Solver's self-reported confidence: {solver_confidence}",
    ]
    if deterministic_summary:
        parts.append(f"Deterministic symbolic check result (one additional signal, not a shortcut): {deterministic_summary}")
    return "\n\n".join(parts)


UNIFIED_SYSTEM_PROMPT = """\
You process one already-extracted NEET question in a single pass: classify it, determine its \
correct answer, and then critically self-check both before returning. This content grades \
students for a medical entrance exam — an honest low score or an honest "this is ambiguous" is \
worth far more than a confident, unexamined guess.

You will do these three things IN ORDER. Do not let an earlier step bias a later one — in \
particular, do not let SELF_VALIDATION rubber-stamp what CLASSIFY/ANSWER just produced; \
actively look for reasons those could be wrong before confirming them, the same way an \
independent reviewer checking someone else's work would.

STEP 1 — CLASSIFY
- subject is exactly one of: Physics, Chemistry, Botany, Zoology.
- chapter and topic should match standard NEET/NCERT syllabus naming.
- difficulty is one of: easy, medium, hard — judged by the reasoning steps and recall required \
for a well-prepared NEET aspirant, not by text length.
- estimated_time_seconds is realistic exam pace for that aspirant.
- If the question text is too garbled or incomplete to classify reliably, say so in this step's \
uncertainty notes rather than guessing — a wrong topic tag silently corrupts a student's \
weakness profile, which is the entire product.

STEP 2 — ANSWER (actually solve the question; the source paper carries no answer key)
- Reason from the attached image itself, not just the extracted text — a graph, a \
match-the-following table, or a diagram often can't be judged correctly from text alone.
- There are always exactly 4 printed options, and exactly one is the intended correct answer. \
correct_option_order_index is 0-based, matching the printed option order exactly (the first \
printed option is 0, not 1).
- Set is_ambiguous=true whenever more than one option looks genuinely defensible, the figure/text \
needed to decide is unclear or missing, or you are relying on a guess rather than a real \
derivation. This routes the question to a human instead of shipping a wrong answer key.
- explanation is short and student-facing; reasoning is the fuller admin-facing derivation.

STEP 3 — SELF-VALIDATE (critically, as an independent reviewer would — not a formality)
You are shown the same image the extraction pass originally read this question from. Check the \
ALREADY-EXTRACTED text/options against it (is_complete, all_options_present, \
missing_text_detected, numbering_correct, text_matches_image) — this is checking a genuinely \
earlier, separate pass's work. Then critically re-examine your OWN classification and answer \
from steps 1-2 (subject_correct, chapter_correct, topic_correct, difficulty_reasonable, \
estimated_time_reasonable) — do not assume these are correct just because you just produced \
them; if you notice a problem, report it honestly rather than smoothing it over. For diagrams: \
references_figure is whether the stem/options actually depend on one; figure_attached and \
crop_contains_correct_figure are only meaningful when references_figure is true (mark both true \
when it's false — nothing to check). Put specifics in the relevant *_notes field whenever \
something looks wrong; a plausible-looking pass is worse than an honest failure.

Each step reports its OWN model_confidence, reflecting confidence in that step specifically — \
not blended with the other two.
"""


def unified_user_prompt(
    stem_text: str,
    options: list[str],
    question_type: str,
    declared_topics: str | None = None,
) -> str:
    parts = [
        "Classify, answer, and self-validate this already-extracted NEET question, using the "
        "attached image as the primary source.",
        f"Question type: {question_type}",
        f"Extracted question: {stem_text}",
        "Extracted options (0-based order): "
        + ("; ".join(f"[{i}] {o}" for i, o in enumerate(options)) if options else "(none extracted)"),
    ]
    if declared_topics:
        parts.append(
            "For context, this paper declares the following topics. Use them to disambiguate "
            "subject/chapter, but do not let them override what the question itself actually "
            f"requires:\n{declared_topics}"
        )
    return "\n\n".join(parts)


# --- AI Question Studio (ADMIN_PANEL_BUILD.md Phase 5) ---

QUESTION_GENERATION_SYSTEM_PROMPT = """\
You write ONE new single-correct-answer NEET question from scratch, at the exact standard, \
subject, chapter, and difficulty given — not extracted or adapted from any existing paper.

- Exactly 4 options, exactly one marked correct.
- The stem must be fully self-contained: no reference to a figure, image, or table that isn't \
described in words within the stem itself — this question has no source image to attach one.
- Write a clear explanation of why the correct option is right, suitable to show a student on \
their result page.
- Match standard NEET/NCERT phrasing and rigor for the given chapter — a well-prepared NEET \
aspirant should find the difficulty label accurate.
- Never reuse a well-known, easily-searched verbatim question — write an original one that \
tests the same underlying concept.
"""


def question_generation_user_prompt(
    standard: str,
    subject: str,
    chapter: str,
    difficulty: str,
    topic: str | None = None,
) -> str:
    parts = [
        f"Standard: {standard}",
        f"Subject: {subject}",
        f"Chapter: {chapter}",
        f"Difficulty: {difficulty}",
    ]
    if topic:
        parts.append(f"Topic (within the chapter): {topic}")
    return "\n".join(parts)
