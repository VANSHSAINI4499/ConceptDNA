"""Removes subject-section titles from the question paper's page text before
questions are split out.

These papers print a chapter title once, at the top of the page where each
subject section starts ("Units and Measurements, Mathematical Tools" before
Q1, "Structure of Atom" before Q46, ...). parse_questions joins every page
into one stream, so that title lands inside the previous question's last
option — real cases in the live bank, always on Q45/Q90/Q135, e.g. option 4
"II, III and IV only          Structure of Atom".

It is NOT a running header (it appears once, not on every page), so a
"repeated across pages" rule can't find it. A page's leading line is
removed only when all three hold:
  1. it comes before the first question anchor on that page — text that
     legitimately continues the previous page's question also sits there,
     which is why 2 and 3 are required too;
  2. it is title-shaped: no option marker, no sentence-ending punctuation,
     short, mostly capitalised words;
  3. its words match a topic from this paper's own cover page ("Topics
     Covered"), or a known canonical chapter. Matching is on word sets,
     because the cover and the page header differ in wording: "Principle of
     Inheritance and Variation" vs "Principles of ...", "Electromagnetic
     Induction and Alternating Current" vs "Electromagnetic Induction,
     Alternating Current".
"""

import re
from dataclasses import dataclass

from app.ai_pipeline.chapter_normalizer import CANONICAL_CHAPTERS
from app.ai_pipeline.pdf_ingest.question_parser import ANCHOR_RE, OPTION_RE

_SUBJECT_LABEL_RE = re.compile(r"^(Physics|Chemistry|Botany|Zoology|Biology|Mathematics|Maths)\s*:?$", re.IGNORECASE)
_COVER_END_RE = re.compile(r"^GENERAL INSTRUCTIONS", re.IGNORECASE)
_WORD_RE = re.compile(r"[a-z]+")
_IGNORED_WORDS = {
    "and", "of", "the", "in", "a", "an", "to", "their", "part", "test", "class", "based", "concepts", "only",
}
_MATCH_COVERAGE = 0.8
_MAX_TITLE_WORDS = 15
_MAX_LONG_TITLE_WORDS = 45


@dataclass(frozen=True)
class StrippedTitle:
    page: int
    text: str


def cover_topics(cover_page_text: str) -> list[str]:
    """Topic lines from the cover's "Topics Covered" block — the lines under
    each "Physics:"/"Chemistry:"/... label, up to GENERAL INSTRUCTIONS."""
    lines = [ln.strip() for ln in cover_page_text.splitlines() if ln.strip()]
    try:
        start = next(i for i, ln in enumerate(lines) if ln.lower().startswith("topics covered")) + 1
    except StopIteration:
        return []
    topics = []
    for ln in lines[start:]:
        if _COVER_END_RE.match(ln):
            break
        if not _SUBJECT_LABEL_RE.match(ln):
            topics.append(ln)
    return topics


def _words(text: str) -> set[str]:
    words = set()
    for w in _WORD_RE.findall(text.lower()):
        if w in _IGNORED_WORDS or len(w) < 2:
            continue
        # Cover vs header wording differs: spelling ("Organization" vs
        # "Organisation"), plurals ("Principles"), and adjective forms
        # ("Atomic Structure" on the page vs "Structure of Atom" on the cover).
        w = w.replace("isation", "ization")
        if len(w) > 3 and w.endswith("s"):
            w = w[:-1]
        if len(w) > 5 and w.endswith(("ic", "al")):
            w = w[:-2]
        words.add(w)
    return words


def _is_title_shaped(line: str, max_words: int = _MAX_TITLE_WORDS) -> bool:
    if OPTION_RE.match(line) or line.rstrip().endswith((".", "?", ";")):
        return False
    alpha = [w for w in re.findall(r"[A-Za-z][A-Za-z\-]*", line)]
    if not alpha or len(alpha) > max_words:
        return False
    content = [w for w in alpha if w.lower() not in _IGNORED_WORDS]
    if not content:
        return False
    return sum(1 for w in content if w[0].isupper()) / len(content) >= 0.6


def _reference_titles(topics: list[str]) -> list[set[str]]:
    refs = [_words(t) for t in topics]
    for chapters in CANONICAL_CHAPTERS.values():
        refs.extend(_words(c) for c in chapters)
        # A section can combine two chapters ("Haloalkanes and Haloarenes,
        # Alcohols, Phenols and Ethers"), so adjacent pairs count too.
        refs.extend(_words(a) | _words(b) for a, b in zip(chapters, chapters[1:]))
    return [r for r in refs if r]


def _is_section_title(line: str, refs: list[set[str]], cover_refs: list[set[str]]) -> bool:
    words = _words(line)
    if not words:
        return False
    # Short header that is (a variant of) a known title.
    if _is_title_shaped(line) and any(len(words & ref) / len(words) >= _MATCH_COVERAGE for ref in refs):
        return True
    # Long header = a whole cover topic plus its subtopic list (real case:
    # fixture p9, "Fundamentals of Botany (...), Cell - The Unit of Life
    # (Part Test)-, What is a Cell? Discovery of The Cell, ..."). Needs the
    # entire topic present and a distinctive topic (3+ words), so a generic
    # one-word chapter like "Evolution" never claims a whole sentence.
    return _is_title_shaped(line, _MAX_LONG_TITLE_WORDS) and any(
        len(ref) >= 3 and len(ref & words) / len(ref) >= 0.9 for ref in cover_refs
    )


def strip_section_titles(
    pages: list[tuple[int, str]], topics: list[str]
) -> tuple[list[tuple[int, str]], list[StrippedTitle]]:
    """pages: [(page_number, page_text), ...]. The first page (the cover) is
    never modified. Returns the cleaned pages and what was removed."""
    refs = _reference_titles(topics)
    cover_refs = [r for r in (_words(t) for t in topics) if r]
    cleaned: list[tuple[int, str]] = []
    stripped: list[StrippedTitle] = []
    for index, (page_number, text) in enumerate(pages):
        if index == 0:
            cleaned.append((page_number, text))
            continue
        first_anchor = ANCHOR_RE.search(text)
        boundary = first_anchor.start() if first_anchor else len(text)
        lines = text.split("\n")
        offset = 0
        remove: set[int] = set()
        seen_content_lines = 0
        continues_title = False
        for i, line in enumerate(lines):
            if offset >= boundary:
                break
            offset += len(line) + 1
            if not line.strip():
                continue
            seen_content_lines += 1
            if seen_content_lines > 2:
                break
            # A wrapped title: the previous stripped line ended mid-list.
            is_title = (continues_title and _is_title_shaped(line, _MAX_LONG_TITLE_WORDS)) or _is_section_title(
                line, refs, cover_refs
            )
            if not is_title:
                break
            remove.add(i)
            stripped.append(StrippedTitle(page_number, line.strip()))
            continues_title = line.rstrip().endswith((",", "-", "–"))
        if remove:
            text = "\n".join(line for i, line in enumerate(lines) if i not in remove)
        cleaned.append((page_number, text))
    return cleaned, stripped
