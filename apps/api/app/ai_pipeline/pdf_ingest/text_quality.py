"""Scores whether a block of native-extracted text is trustworthy, or needs
the vision fallback (plan §7 Phase 4: "native text extraction first; OCR
fallback when extraction is insufficient").

Real, live finding against both fixture PDFs (see the Phase 4 report): plain
prose (assertion/reason, match-the-following labels, factual recall
questions) extracts perfectly. Anything containing an embedded equation-editor
object (fractions, exponents, dimensional-formula boxes) extracts as
out-of-order fragments and Private-Use-Area glyphs with no recoverable
meaning — the same corruption class that motivated the original vision-first
pipeline (see Architecture.md). This is a per-question distinction, not a
per-document one: a single question paper mixes both kinds freely.
"""

from dataclasses import dataclass

PUA_RANGES = ((0xE000, 0xF8FF), (0xF0000, 0xFFFFD), (0x100000, 0x10FFFD))

# Calibrated against the real fixture: clean questions measured 0 PUA chars;
# every question independently confirmed math-corrupted in the Phase 4 probe
# (Q2, Q5, Q6, Q22, Q25, Q26, Q33, Q35-37, Q41-44...) measured >=1. Any PUA
# presence is already a strong, specific signal for this document family —
# not a density threshold, since even one such glyph means a symbol-font
# character was silently substituted with no defined meaning.
PUA_CHAR_TOLERANCE = 0

# A garbled equation-editor block reliably produces many very short lines
# (single operators/exponents on their own line). Plain prose essentially
# never does, even wrapped. Calibrated loosely; PUA presence is the primary
# signal and this is a secondary corroborating one for blocks with no PUA
# chars but visibly fragmented layout.
SHORT_LINE_MAX_CHARS = 3
SHORT_LINE_RATIO_THRESHOLD = 0.35


def _is_pua(codepoint: int) -> bool:
    return any(lo <= codepoint <= hi for lo, hi in PUA_RANGES)


@dataclass(frozen=True)
class TextQuality:
    pua_char_count: int
    short_line_ratio: float
    trusted: bool
    reasons: list[str]


def assess(text: str) -> TextQuality:
    pua_count = sum(1 for c in text if _is_pua(ord(c)))
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    short_lines = [ln for ln in lines if len(ln) <= SHORT_LINE_MAX_CHARS]
    short_ratio = (len(short_lines) / len(lines)) if lines else 0.0

    reasons = []
    trusted = True
    if pua_count > PUA_CHAR_TOLERANCE:
        trusted = False
        reasons.append(f"{pua_count} private-use-area glyph(s) — symbol-font substitution, no recoverable meaning")
    if short_ratio > SHORT_LINE_RATIO_THRESHOLD:
        trusted = False
        reasons.append(f"{short_ratio:.0%} of lines are fragment-length (<={SHORT_LINE_MAX_CHARS} chars) — likely a broken equation layout")

    return TextQuality(pua_char_count=pua_count, short_line_ratio=short_ratio, trusted=trusted, reasons=reasons)
