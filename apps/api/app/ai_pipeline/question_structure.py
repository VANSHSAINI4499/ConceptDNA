"""Structured-question-content initiative, Phase 2: deterministic
question-type detection + structured-content extraction, shared by both
extraction engines (pdf_ingest, local_extraction) at persist time, and by
scripts/classify_question_structure.py (the Phase 0 audit this module was
built from). One source of truth for the regex patterns, so the audit's
counts and the live pipelines' behavior can never drift apart.

No LLM anywhere in this module, per plan §0: an LLM may assist with
classification but must never invent question text — this is pure text-layer
parsing of what pdf_ingest/local_extraction already extracted.

Two separate concerns, deliberately not conflated:
- `resolve_question_type()` decides the one QuestionType value the
  `questions.question_type` column holds. It always returns a value —
  worst case `single_correct` — because the column is required.
- `extract_structured_content()` decides the `Question.structured_content`
  JSONB payload. It returns None whenever the shape can't be pulled apart
  with full confidence (every expected part present, non-empty, unambiguous
  marker positions) rather than guess or ship a partial/wrong structure —
  a wrong List-I/List-II pairing shown to a student is a correctness bug,
  not a cosmetic one. The caller is expected to still persist the detected
  question_type and flag the row for review in that case.

`classify_and_extract()` is the one call both persist.py modules actually
want: type + structured_content + any review reasons in one shot.
"""

import re

_MATCH_FOLLOWING_RE = re.compile(
    r"match\s+(the\s+)?following|match\s+list[\s-]*i\b|list[\s-]*i\b.*list[\s-]*ii\b",
    re.IGNORECASE | re.DOTALL,
)
_ASSERTION_RE = re.compile(r"\bassertion\b", re.IGNORECASE)
_REASON_RE = re.compile(r"\breason\b", re.IGNORECASE)
_STATEMENT_I_RE = re.compile(r"\bstatement[\s-]*i\b", re.IGNORECASE)
_STATEMENT_II_RE = re.compile(r"\bstatement[\s-]*ii\b", re.IGNORECASE)
_STATEMENT_III_RE = re.compile(r"\bstatement[\s-]*iii\b", re.IGNORECASE)
_HOW_MANY_CORRECT_RE = re.compile(r"how many|number of correct|correct statements?", re.IGNORECASE)
_FIGURE_RE = re.compile(
    r"the figure shows|given figure|as shown in (the )?(figure|graph|diagram)|"
    r"figure below|graph below|diagram below",
    re.IGNORECASE,
)

_STRUCTURAL_TYPES = frozenset({"assertion_reason", "statement_pair", "multi_statement_count", "match_following"})


def classify_structure(stem_text: str, has_figure: bool = False) -> list[str]:
    """Returns every pattern that matched — identical logic to Phase 0's
    audit classifier (moved here so the audit script imports this instead
    of keeping its own copy). A question type is only assigned
    unambiguously by `resolve_question_type()` when exactly one
    non-image_dependent pattern fires."""
    text = stem_text or ""
    matches: list[str] = []

    if _MATCH_FOLLOWING_RE.search(text):
        matches.append("match_following")
    if _ASSERTION_RE.search(text) and _REASON_RE.search(text):
        matches.append("assertion_reason")
    if _STATEMENT_I_RE.search(text) and _STATEMENT_II_RE.search(text):
        if _STATEMENT_III_RE.search(text) or _HOW_MANY_CORRECT_RE.search(text):
            matches.append("multi_statement_count")
        else:
            matches.append("statement_pair")
    if has_figure or _FIGURE_RE.search(text):
        matches.append("image_dependent")

    if not matches:
        matches.append("single_correct")
    return matches


def resolve_question_type(stem_text: str, has_figure: bool = False) -> tuple[str, list[str]]:
    """Collapses classify_structure()'s (possibly multi-)match list into the
    one value `questions.question_type` can hold.

    Policy: image_dependent is a co-occurring rendering signal, not a
    competing structural category — a question can be both assertion_reason
    and image-dependent (real example in the live bank: an assertion/reason
    question that also references a figure). So a single non-image match
    wins even when image_dependent also fired. More than one non-image
    match is genuine ambiguity — Phase 0's audit found this on well under
    1% of the real bank — and is handled the same way as everywhere else in
    this codebase: recorded honestly (kept `single_correct` + a review
    reason), never a silent pick.
    """
    matches = classify_structure(stem_text, has_figure)
    non_image = [m for m in matches if m != "image_dependent"]

    if len(non_image) == 1:
        return non_image[0], []
    if not non_image and "image_dependent" in matches:
        return "image_dependent", []
    if not non_image:
        return "single_correct", []
    return "single_correct", [f"ambiguous structure: matched {non_image}; kept single_correct pending manual review"]


# --- structured_content extraction -----------------------------------------

_ASSERTION_LABEL_RE = re.compile(r"Assertion\s*\(?A\)?\s*:?\s*", re.IGNORECASE)
_REASON_LABEL_RE = re.compile(r"Reason\s*\(?R\)?\s*:?\s*", re.IGNORECASE)
_STATEMENT_LABEL_RE = re.compile(r"Statement[\s-]*([IVX]+)\s*:?\s*", re.IGNORECASE)
_MATCH_LETTER_RE = re.compile(r"\(([A-D])\)")
_MATCH_ROMAN_RE = re.compile(r"\((IV|III|II|I)\)")
# The stock closing instruction ("In the light of the above statements,
# choose the most appropriate answer from the options given below." or, for
# multi_statement_count, "How many of the above statements are correct?")
# is not part of any statement/assertion/reason's actual content — strip it
# off whichever part it trails, never leave it fused onto the last part.
_TRAILING_INSTRUCTION_RE = re.compile(
    r"\b(In the light of|In view of|Choose the (most appropriate|correct) answer|"
    r"How many (of the )?(above )?statements? (is|are)).*$",
    re.IGNORECASE | re.DOTALL,
)


def _extract_assertion_reason(stem_text: str) -> dict | None:
    text = stem_text or ""
    assertion_matches = list(_ASSERTION_LABEL_RE.finditer(text))
    reason_matches = list(_REASON_LABEL_RE.finditer(text))
    if not assertion_matches or not reason_matches:
        return None
    # These papers describe the labels in an intro sentence before actually
    # using them ("...one is labelled as Assertion A and the other is
    # labelled as Reason R: Assertion A: <real content>...") — the REAL
    # label is always the last occurrence of each, confirmed against the
    # live bank's real stem text.
    a_label = assertion_matches[-1]
    r_label = reason_matches[-1]
    if a_label.start() >= r_label.start():
        return None
    assertion_text = text[a_label.end() : r_label.start()].strip()
    reason_text = _TRAILING_INSTRUCTION_RE.sub("", text[r_label.end() :]).strip()
    if not assertion_text or not reason_text:
        return None
    return {"assertion": assertion_text, "reason": reason_text}


def _extract_statements(stem_text: str) -> dict | None:
    text = stem_text or ""
    matches = list(_STATEMENT_LABEL_RE.finditer(text))
    if len(matches) < 2:
        return None
    # Last occurrence per numeral, same defensive reasoning as
    # _extract_assertion_reason above (in case a numeral is named in an
    # intro sentence before its real, content-bearing label).
    by_numeral: dict[str, re.Match] = {}
    for m in matches:
        by_numeral[m.group(1).upper()] = m
    ordered = sorted(by_numeral.values(), key=lambda m: m.start())
    if len(ordered) < 2:
        return None

    statements: list[str] = []
    for i, m in enumerate(ordered):
        seg_end = ordered[i + 1].start() if i + 1 < len(ordered) else len(text)
        content = text[m.end() : seg_end]
        if i == len(ordered) - 1:
            content = _TRAILING_INSTRUCTION_RE.sub("", content)
        content = content.strip()
        if not content:
            return None
        statements.append(content)
    return {"statements": statements}


def _extract_match_following(stem_text: str) -> dict | None:
    text = stem_text or ""
    markers: list[tuple[int, int, str, str]] = []
    for m in _MATCH_LETTER_RE.finditer(text):
        markers.append((m.start(), m.end(), "letter", m.group(1)))
    for m in _MATCH_ROMAN_RE.finditer(text):
        markers.append((m.start(), m.end(), "roman", m.group(1)))
    markers.sort(key=lambda t: t[0])

    letters_found = [label for _, _, kind, label in markers if kind == "letter"]
    romans_found = [label for _, _, kind, label in markers if kind == "roman"]
    # Only the standard 4-pair List-I/List-II shape is structured here — a
    # rarer 5-pair (or otherwise malformed) table correctly falls through to
    # None (honestly unparsed) rather than a wrong or partial guess.
    if len(letters_found) != 4 or set(letters_found) != {"A", "B", "C", "D"}:
        return None
    if len(romans_found) != 4 or set(romans_found) != {"I", "II", "III", "IV"}:
        return None

    list_i: dict[str, str] = {}
    list_ii: dict[str, str] = {}
    for i, (_start, end, kind, label) in enumerate(markers):
        seg_end = markers[i + 1][0] if i + 1 < len(markers) else len(text)
        content = text[end:seg_end]
        if i == len(markers) - 1:
            content = _TRAILING_INSTRUCTION_RE.sub("", content)
        content = content.strip()
        if not content:
            return None
        (list_i if kind == "letter" else list_ii)[label] = content

    return {"list_i": list_i, "list_ii": list_ii}


def compute_intro_text(question_type: str, stem_text: str) -> str | None:
    """The portion of stem_text BEFORE the type-specific content that
    extract_structured_content() already pulls into structured fields —
    e.g. "Match List-I with List-II." before the table, or "Given below
    are two statements..." before the Assertion/Reason boxes.

    Structured-question-content initiative, Phase 4 follow-up: without
    this, a student sees the SAME content twice — once as an unbroken
    prose dump, once in the clean table/blocks below it (real user report,
    2026-09-18). Reuses the exact same boundary regexes as the extractors
    above, so the cut point can never drift from what was actually pulled
    out. Callers must only use this to REPLACE stem_text in a display when
    structured_content is ALSO non-None for that question — it says
    nothing on its own about whether extraction actually succeeded, and an
    editable "raw source" view (e.g. the admin editor's edit textarea)
    must keep showing the real, full stem_text regardless, never this.
    """
    text = stem_text or ""
    if question_type == "assertion_reason":
        assertion_matches = list(_ASSERTION_LABEL_RE.finditer(text))
        reason_matches = list(_REASON_LABEL_RE.finditer(text))
        if not assertion_matches or not reason_matches:
            return None
        a_label = assertion_matches[-1]
        r_label = reason_matches[-1]
        if a_label.start() >= r_label.start():
            return None
        return text[: a_label.start()].strip() or None
    if question_type in ("statement_pair", "multi_statement_count"):
        matches = list(_STATEMENT_LABEL_RE.finditer(text))
        if len(matches) < 2:
            return None
        first_pos = min(m.start() for m in matches)
        return text[:first_pos].strip() or None
    if question_type == "match_following":
        positions = [m.start() for m in _MATCH_LETTER_RE.finditer(text)] + [
            m.start() for m in _MATCH_ROMAN_RE.finditer(text)
        ]
        if not positions:
            return None
        return text[: min(positions)].strip() or None
    return None


def extract_structured_content(question_type: str, stem_text: str) -> dict | None:
    """Best-effort, deterministic extraction of the type-specific payload
    for `Question.structured_content`. Returns None when the shape can't be
    pulled apart with full confidence — never a fabricated or partial
    structure (see module docstring)."""
    if question_type == "assertion_reason":
        return _extract_assertion_reason(stem_text)
    if question_type in ("statement_pair", "multi_statement_count"):
        return _extract_statements(stem_text)
    if question_type == "match_following":
        return _extract_match_following(stem_text)
    return None


def classify_and_extract(stem_text: str, has_figure: bool = False) -> tuple[str, dict | None, list[str]]:
    """One call combining type resolution + structured-content extraction —
    what both persist.py call sites actually want. Returns
    (question_type, structured_content, review_reasons)."""
    question_type, reasons = resolve_question_type(stem_text, has_figure)
    structured = extract_structured_content(question_type, stem_text)
    if structured is None and question_type in _STRUCTURAL_TYPES:
        reasons = reasons + [
            f"detected as {question_type} but structured_content could not be confidently "
            "parsed from the extracted text — needs manual entry"
        ]
    return question_type, structured, reasons
