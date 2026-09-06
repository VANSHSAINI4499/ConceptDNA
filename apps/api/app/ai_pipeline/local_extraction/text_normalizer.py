"""LOCAL_EXTRACTION_PIPELINE.md Phase 4 — text_normalizer: whitespace,
line-break joining, Unicode normalization, common OCR artifacts, and
option-label cleanup. Deliberately does NOT touch formula-region text — a
FormulaBlock's `latex` is produced by the formula recognizer (Phase 5), not
this normalizer, and rewriting it here risks corrupting valid LaTeX escapes.
"""

from __future__ import annotations

import re
import unicodedata

# OCR frequently confuses these — safe, unambiguous fixes for text meant to
# be read as an option label or plain prose (never applied to LaTeX).
_OCR_ARTIFACT_FIXES = [
    (re.compile(r"[‘’]"), "'"),  # curly single quotes
    (re.compile(r"[“”]"), '"'),  # curly double quotes
    (re.compile(r"–|—"), "-"),  # en/em dash
    (re.compile(r" "), " "),  # non-breaking space
]

# "(1)" "(A)" "1)" "A." "1." — the printed marker at the start of an option
# line, captured so callers can split label from value without a second
# regex pass over slightly different formats.
OPTION_LABEL_RE = re.compile(r"^\s*[\(\[]?\s*([1-4]|[A-Da-d])\s*[\)\].:]\s*")


def normalize_text(text: str) -> str:
    """General-purpose cleanup for a text/title/option block's OCR output."""
    if not text:
        return ""
    normalized = unicodedata.normalize("NFKC", text)
    for pattern, replacement in _OCR_ARTIFACT_FIXES:
        normalized = pattern.sub(replacement, normalized)
    # Collapse OCR's tendency to break one visual line into several
    # newline-joined fragments, but keep genuine paragraph breaks (blank
    # line) intact.
    normalized = re.sub(r"[ \t]+", " ", normalized)
    normalized = re.sub(r"\n{3,}", "\n\n", normalized)
    normalized = re.sub(r"(?<!\n)\n(?!\n)", " ", normalized)
    return normalized.strip()


def split_option_label(text: str) -> tuple[str | None, str]:
    """('(2)', 'value') from a raw OCR'd option line, or (None, text) if no
    recognizable marker is present — never guesses a label that isn't
    actually printed."""
    match = OPTION_LABEL_RE.match(text)
    if not match:
        return None, text.strip()
    label = match.group(1).upper()
    remainder = text[match.end():].strip()
    return label, remainder
