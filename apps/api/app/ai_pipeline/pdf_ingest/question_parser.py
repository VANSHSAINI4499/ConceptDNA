"""Deterministic question/option extraction from a question-paper PDF's
native text layer (plan §7 Phase 4). No LLM call anywhere in this module —
per plan §0, an LLM may assist with classification/disambiguation but must
never invent question text, options, or answers, and this module owns the
one thing that must stay 100% deterministic: what the paper actually says.

`question_number` is the deterministic anchor (plan §0), never stream
position — a question's own printed number is trusted even when it is
physically out of order in the extracted text stream (confirmed live: on
this fixture, question 8 appears in the raw text stream AFTER question 17,
almost certainly a layout artifact around a figure). Detecting that kind of
anomaly sets `sequence_anomaly`, it never causes a silent misassignment.

Any ambiguity (duplicate/ambiguous anchor, option count != 4, low text
quality per text_quality.py) sets `needs_review=True` with a human-readable
reason — the record is still emitted with its best-effort content, never
silently dropped (plan §5).
"""

import re
from dataclasses import dataclass, field

from app.ai_pipeline.pdf_ingest.text_quality import TextQuality, assess

# Anchor: a line starting with 1-3 digits + "." — optionally followed by the
# stem's first words on the same line (confirmed live: Physics/Chemistry
# questions put the stem on the next line; Botany/Zoology questions in this
# same document put it on the same line — both are real, both must parse).
# Leading spaces allowed: some papers print " 91." (real case, two live
# papers), and a line-start-only match missed that question entirely — its
# whole stem and options were swallowed into the previous question's last
# option.
# A digit straight after the "." makes it a decimal, never an anchor: real
# case, a match list's "5.6 L of O2 at STP" line was taken as question 5,
# won against the real Q5, and cut the real Q71 short.
ANCHOR_RE = re.compile(r"^[ \t]*(?P<num>\d{1,3})\.(?!\d)[ \t]*(?P<same_line>\S.*)?$", re.MULTILINE)

# An option marker: "(1)".."(4)" alone at the start of a line. Deliberately
# anchored to line-start, not searched mid-line, so a coordinate pair like
# "(a, 3)" or a Match-the-following "(I)" roman-numeral marker can never be
# mistaken for it (neither matches: multi-char and non-digit respectively).
OPTION_RE = re.compile(r"^\((?P<num>[1-4])\)[ \t]*", re.MULTILINE)

# Fallback cap on how far past a candidate anchor to look for option
# markers, used only when there's no next raw candidate to bound the window
# (the very last candidate in the document). Real bug found and fixed via
# this exact fixture: a fixed lookahead window (previously 900 chars, used
# for every candidate regardless of what followed it) let page 1's
# "GENERAL INSTRUCTIONS" numbered list (also happens to run 1-9) see past
# the page 1/2 boundary into page 2's real question options, scoring a fake
# "8." instructions-list item as a plausible question anchor and winning
# the duplicate-number tie-break against the real question 8 — silently
# replacing question 8's actual content with an instructions sentence, and
# corrupting the stream-order sequence-anomaly check for everything near it.
# Fix: score each candidate only up to the position of the NEXT raw
# candidate (see _candidate_score), never past it — an instructions item is
# immediately followed by the next instructions item, well before any real
# option marker, so it now correctly scores 0.
ANCHOR_LOOKAHEAD_CHARS = 900

# Rescue pass (see _rescue_candidates) only: option markers that are
# indented, and options lettered (A)-(D) instead of numbered. Neither is
# accepted by the main pass — a stem's own match list is full of "(A)"
# lines — so they're only consulted for a question number that would
# otherwise be missing entirely.
_INDENTED_OPTION_RE = re.compile(r"^[ \t]*\((?P<num>[1-4])\)", re.MULTILINE)
_LETTER_OPTION_RE = re.compile(r"^[ \t]*\((?P<letter>[A-D])\)[ \t]*", re.MULTILINE)


@dataclass(frozen=True)
class ParsedOption:
    order_index: int  # 1-4
    text: str


@dataclass(frozen=True)
class ParsedQuestion:
    question_number: int
    stem_text: str
    options: list[ParsedOption]
    source_page: int
    needs_review: bool
    review_reasons: list[str] = field(default_factory=list)
    sequence_anomaly: bool = False
    text_quality: TextQuality | None = None
    # "text_layer" (as parsed) or "vision_recovered" (stem and/or options
    # rewritten from a vision re-read by vision_recovery.py).
    content_source: str = "text_layer"


def _page_of(offset: int, page_offsets: list[tuple[int, int]]) -> int:
    """page_offsets: [(start_offset, page_number), ...] ascending by offset."""
    page = page_offsets[0][1]
    for start, pnum in page_offsets:
        if offset >= start:
            page = pnum
        else:
            break
    return page


def _candidate_score(combined: str, pos: int, window_end: int) -> int:
    """How many of (1)(2)(3)(4), in order, appear between this candidate
    anchor and `window_end` (bounded by the next raw candidate — see
    parse_questions). 0 means "not a real question start" territory."""
    window = combined[pos:window_end]
    found = [m.group("num") for m in OPTION_RE.finditer(window)]
    score = 0
    for expected in ("1", "2", "3", "4"):
        if expected in found:
            score += 1
        else:
            break
    return score


def _letter_options_as_numbers(block: str) -> str | None:
    """Rewrites a block whose options are lettered "(A)".."(D)" to use
    "(1)".."(4)", or returns None. Only the LAST run of A, B, C, D (in that
    order, each at a line start) is treated as the options, so an earlier
    "(A)" in the stem is left alone. Real case: a live paper's Q127
    (Assertion-Reason) printed its options as (A)-(D)."""
    matches = list(_LETTER_OPTION_RE.finditer(block))
    starts = [i for i, m in enumerate(matches) if m.group("letter") == "A"]
    for i in reversed(starts):
        run = [matches[i]]
        for m in matches[i + 1:]:
            if m.group("letter") == "BCD"[len(run) - 1]:
                run.append(m)
                if len(run) == 4:
                    break
        if len(run) == 4:
            out = block
            for k, m in reversed(list(enumerate(run, start=1))):
                out = out[: m.start()] + f"({k}) " + out[m.end():]
            return out
    return None


def _rescue_candidates(
    combined: str, raw_anchors: list[tuple[int, int]], have: set[int]
) -> dict[int, tuple[int, bool]]:
    """Second chance for question numbers with NO candidate after the main
    pass (they would otherwise be silently missing). Returns
    {number: (position, uses_letter_options)}.

    Three real causes, all from live papers, each of which ended the main
    pass's scoring window before the question's own options:
      * a decimal in the stem read as an anchor ("5.6 L of O2" -> "5.",
        "3.0 ampere" -> "3.");
      * an equation fragment read as an anchor (a lone "7." inside Q29's
        garbled formula);
      * indented option markers ("          (1) S. L. Miller").
    The window here runs to the next raw anchor with a HIGHER number, so a
    lower-numbered fragment can't cut it short. That rule is only safe in
    this pass: in the main pass it would let a page-1 instructions item
    "9." see every real question's options and win the tie-break against
    the real Q9 — here a number is only considered when nothing else
    claims it, so there is nothing for it to win against."""
    rescued: dict[int, tuple[int, bool]] = {}
    for i, (n, pos) in enumerate(raw_anchors):
        if n in have or n in rescued:
            continue
        end = next(
            (p for k, p in raw_anchors[i + 1:] if k > n),
            min(pos + ANCHOR_LOOKAHEAD_CHARS, len(combined)),
        )
        window = combined[pos:end]
        found = {m.group("num") for m in _INDENTED_OPTION_RE.finditer(window)}
        if found >= {"1", "2", "3", "4"}:
            rescued[n] = (pos, False)
        elif _letter_options_as_numbers(window) is not None:
            rescued[n] = (pos, True)
    return rescued


# A real option never legitimately contains a URL or a run of 3+ separator
# symbols — both are strong, paper-format-agnostic signals that we've run
# past the real content into page boilerplate (footer/QR-code/helpline
# text). Used only to bound the LAST option found in a block; see
# _split_options's real-bug comment below for why that one specifically
# needs it and the others don't.
_LAST_OPTION_BOILERPLATE_RE = re.compile(r"([■\*\-=~_]{3,}|https?://\S+)", re.IGNORECASE)


def _find_sequential_option_markers(block: str) -> list[tuple[int, int, int]]:
    """Finds options 1-4, returned in STREAM-POSITION order (for correct
    content boundaries) but each tagged with its own captured number (for
    correct identity) — two real, independently confirmed layout quirks on
    this fixture need both properties at once, and fixing one naively broke
    the other (found via the diff-before-persist step, not by inspection):

    1. Real bug (Q13/28/36/65/74/91/101/119/138): a math-notation-disrupted
       line can put TWO markers on one physical text line — the second
       marker never starts its own line, so a line-start-only scan misses
       it entirely and silently absorbs its marker+text into the previous
       option.
    2. Real bug introduced by an earlier, naive fix for (1) (Q143): some
       questions print options in a 2-column grid, and the raw text stream
       reads them interleaved out of numeric order (e.g. "(1)...(3)...
       (2)...(4)...") — each one DOES start its own line here. A "search
       for 1, then for 2 starting after wherever 1 was found" approach
       treats "3" as an obstacle sitting between 1 and 2, and wrongly
       swallows it into option 1's content. The fix for (1) must never
       break this — every marker that already starts its own line, in any
       order, is trusted as-is.

    Algorithm: first, a single line-start-only scan (immune to problem 2 by
    construction — order doesn't matter, only identity and position).
    Whatever number is still genuinely missing after that (problem 1) is
    then searched for, but ONLY within the specific text segment bounded by
    its two positional neighbors among what's already been found — never a
    blind whole-block search, which is exactly what would reintroduce
    problem 2's failure (a "(1)...and (2)" reference inside a much later,
    already-identified option is never in the segment being searched).
    """
    found: dict[int, tuple[int, int]] = {}
    for m in OPTION_RE.finditer(block):
        n = int(m.group("num"))
        if n not in found:  # first occurrence wins; a repeat is a separate ambiguity, not handled here
            found[n] = (m.start(), m.end())

    missing = [n for n in (1, 2, 3, 4) if n not in found]
    for n in missing:
        ordered = sorted(((num, s, e) for num, (s, e) in found.items()), key=lambda t: t[1])
        # Search each gap between currently-known markers (by position) for
        # the missing number embedded mid-line, closest neighbor first.
        for i, (_num, _s, e) in enumerate(ordered):
            seg_end = ordered[i + 1][1] if i + 1 < len(ordered) else len(block)
            m = re.search(rf"\({n}\)[ \t]*", block[e:seg_end])
            if m:
                found[n] = (e + m.start(), e + m.end())
                break
        # Also check the segment before the very first known marker, and
        # (if nothing is known yet at all) the whole block — covers a
        # missing option 1 sharing the stem's own line, though not observed
        # on this fixture.
        if n not in found:
            seg_end = ordered[0][1] if ordered else len(block)
            m = re.search(rf"\({n}\)[ \t]*", block[0:seg_end])
            if m:
                found[n] = (m.start(), m.end())

    return sorted(((num, s, e) for num, (s, e) in found.items()), key=lambda t: t[1])


def _split_options(block: str) -> tuple[str, list[ParsedOption], list[str]]:
    reasons = []
    markers = _find_sequential_option_markers(block)
    if not markers:
        return block.strip(), [], ["no option markers found in block"]

    stem = block[: markers[0][1]].strip()
    options: list[ParsedOption] = []
    for i, (num, _start, end) in enumerate(markers):
        content_end = markers[i + 1][1] if i + 1 < len(markers) else len(block)
        text = block[end:content_end].strip()

        if i == len(markers) - 1:
            # Real bug found and fixed via this exact fixture: the very
            # last question in a document has no next question to bound
            # its last option, so it previously absorbed everything to
            # end-of-document — including the source paper's own trailing
            # footer (QR-code feedback prompt, app-download links, a
            # helpline notice). Truncating on the first boilerplate
            # signpost, rather than trusting "end of document", fixes this
            # without hardcoding this specific vendor's footer text.
            boilerplate = _LAST_OPTION_BOILERPLATE_RE.search(text)
            if boilerplate:
                truncated = text[: boilerplate.start()].strip()
                # Only a review-worthy event if the truncation left nothing
                # behind — i.e. real option content may have begun at/after
                # the boilerplate marker. A clean, non-empty option before
                # the marker (the common case: "B and D\n\n■■■...") means
                # the separator was exactly what it looked like and nothing
                # real was cut, so it is not flagged (was a persistent
                # false-positive on the fixture's Q180).
                if not truncated:
                    reasons.append(
                        f"option {num} was empty after trailing page boilerplate "
                        "(separator/URL) was removed — the real option text may "
                        "have been lost in the page footer"
                    )
                text = truncated

        options.append(ParsedOption(order_index=num, text=text))

    if len(options) < 4:
        reasons.append(f"found only {len(options)} of 4 expected options")

    return stem, options, reasons


def parse_questions(pages: list[tuple[int, str]], expected_max: int = 180) -> list[ParsedQuestion]:
    """pages: [(page_number, page_text), ...] in document order."""
    combined = ""
    page_offsets: list[tuple[int, int]] = []
    for pnum, text in pages:
        page_offsets.append((len(combined), pnum))
        combined += text

    # Pass 1: collect every raw candidate anchor (any digit+period line in
    # range) with its position, EXCLUDING same-line continuations with no
    # alphabetic character. Real bug found and fixed via this exact
    # fixture, in two shapes: a garbled-math block can isolate a bare
    # decimal literal like "17.81" (one of a rectangle's side lengths, Q28's
    # own stem) onto its own line, or a fragment like "6.6 10" (from
    # "6.6x10^-34", Q56's own stem) — both parse identically to a genuine
    # "17. <stem text>" anchor. A real question's same-line continuation is
    # always either empty (number alone, stem starts next line) or actual
    # words (confirmed: the Botany/Zoology "100. Which of the following..."
    # pattern) — never bare digits/symbols with no letters at all. A first
    # attempt only rejected purely-numeric continuations ("81"), which
    # missed "6 10" (numeric + a space, still zero letters) and still
    # dropped Q56 — fixed by checking for the presence of any letter
    # instead of the absence of any non-digit.
    raw_anchors = [
        (int(m.group("num")), m.start())
        for m in ANCHOR_RE.finditer(combined)
        if 1 <= int(m.group("num")) <= expected_max
        and not (m.group("same_line") and not re.search(r"[A-Za-z]", m.group("same_line")))
    ]

    # Pass 2: score each one only up to the NEXT raw candidate's position —
    # never a fixed lookahead — so a short, densely-numbered block (like a
    # general-instructions list) can't see past its own neighbors into an
    # unrelated real question's options (see ANCHOR_LOOKAHEAD_CHARS comment).
    candidates: list[tuple[int, int, int]] = []  # (number, position, score)
    for i, (n, pos) in enumerate(raw_anchors):
        window_end = raw_anchors[i + 1][1] if i + 1 < len(raw_anchors) else min(pos + ANCHOR_LOOKAHEAD_CHARS, len(combined))
        score = _candidate_score(combined, pos, window_end)
        if score >= 1:  # at least one option marker before the next numbered line — plausible question start
            candidates.append((n, pos, score))

    # Pass 2: for numbers with multiple candidates, keep the highest-scoring
    # one (tie -> earliest position). Numbers with zero candidates are
    # reported missing by the caller (they simply won't appear in the result).
    best_by_number: dict[int, tuple[int, int]] = {}  # number -> (position, score)
    ambiguous_numbers: set[int] = set()
    for n, pos, score in candidates:
        if n not in best_by_number:
            best_by_number[n] = (pos, score)
        else:
            ambiguous_numbers.add(n)
            if score > best_by_number[n][1]:
                best_by_number[n] = (pos, score)

    rescued = _rescue_candidates(combined, raw_anchors, set(best_by_number))
    letter_numbers = {n for n, (_pos, letters) in rescued.items() if letters}

    # Pass 3: sort by STREAM POSITION (not number) to carve contiguous
    # blocks — a question's own position, whatever its printed number, is
    # what bounds its real text in the document.
    ordered = sorted(
        [(pos, n) for n, (pos, _score) in best_by_number.items()]
        + [(pos, n) for n, (pos, _letters) in rescued.items()]
    )

    results: list[ParsedQuestion] = []
    prev_number = 0
    for i, (pos, n) in enumerate(ordered):
        end = ordered[i + 1][0] if i + 1 < len(ordered) else len(combined)
        # Skip past the anchor line itself (the number + ".") to the stem.
        anchor_match = ANCHOR_RE.match(combined, pos) or re.match(r"^\d{1,3}\.[ \t]*", combined[pos:])
        block_start = pos
        block = combined[block_start:end]
        # Strip the leading "N." token from the block before stem/option split.
        block = re.sub(r"^[ \t]*\d{1,3}\.[ \t]*", "", block, count=1)
        if n in letter_numbers:
            block = _letter_options_as_numbers(block) or block

        stem, options, split_reasons = _split_options(block)
        quality = assess(stem + " " + " ".join(o.text for o in options))

        reasons = list(split_reasons)
        # Stream-position order != printed-number order is normal on this
        # document family: a 2-column layout, and any question carrying a
        # figure, gets physically displaced in the extracted text stream
        # (see the module docstring — Q8 reads after Q17 on the fixture).
        # The printed number is the trusted anchor regardless and nothing
        # is misassigned, so `sequence_anomaly` is kept as a record-level
        # signal but is NOT a review reason and does NOT drive
        # needs_review — it was producing three false positives per real
        # displacement (the displaced question plus both its stream
        # neighbours) and needlessly depressing confidence on rows that
        # parsed perfectly. Genuine numbering problems (a duplicate/
        # ambiguous anchor, a number with no candidate at all, an
        # out-of-range number) are each caught by their own dedicated
        # check elsewhere.
        sequence_anomaly = n != prev_number + 1 and prev_number != 0
        if n in ambiguous_numbers:
            reasons.append("multiple candidate anchors found for this question number; kept the best-scoring one")
        if not quality.trusted:
            reasons.extend(quality.reasons)

        needs_review = bool(split_reasons) or (n in ambiguous_numbers) or not quality.trusted

        results.append(
            ParsedQuestion(
                question_number=n,
                stem_text=stem,
                options=options,
                source_page=_page_of(pos, page_offsets),
                needs_review=needs_review,
                review_reasons=reasons,
                sequence_anomaly=sequence_anomaly,
                text_quality=quality,
            )
        )
        prev_number = n

    return results
