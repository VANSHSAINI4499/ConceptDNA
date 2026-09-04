"""Standard normalization (plan §7 Phase 5): admin selection at manual
upload is the primary source of truth — this module exists to (a) validate
that selection is one of the three canonical values, and (b) normalize a
document-derived hint (filename, PDF footer text) into the same canonical
form so it can be cross-checked against the admin's choice, never to
override it. Unresolved input returns None — the caller decides what "None"
means for its context (needs_review), this function never guesses.
"""

import re

CANONICAL_STANDARDS = ("11th", "12th", "dropper")

# Real bug found live (Phase 9 backfill run): Python's \b word boundary
# treats underscore as a word character, so \bdropper\b never matches
# "_DROPPER_" — no letter<->underscore transition exists for \b to fire on.
# This was never caught by the original test suite because every test
# case and every PDF-text-derived standard_hint used space/comma
# separators, never underscores — but the OLD pipeline's real upload
# filenames (e.g. "AITS-05_DROPPER_Set-01...") are underscore-delimited
# throughout. Fixed with letter-based lookaround (not preceded/followed by
# a LETTER) instead of \b (not preceded/followed by a WORD character) — so
# underscores, digits, hyphens, and punctuation all correctly act as
# separators, while still refusing to match inside a longer word.
_DROPPER_RE = re.compile(r"(?<![A-Za-z])(dropper|repeater)(?![A-Za-z])", re.IGNORECASE)
_TWELFTH_RE = re.compile(r"(?<![A-Za-z0-9])(12|xii)(?![A-Za-z0-9])", re.IGNORECASE)
_ELEVENTH_RE = re.compile(r"(?<![A-Za-z0-9])(11|xi)(?![A-Za-z0-9])", re.IGNORECASE)


def normalize_standard(raw: str | None) -> str | None:
    """Examples that must resolve: '11', 'XI', 'Class 11', '11th Standard'
    -> '11th'; '12', 'XII', 'Class 12', '12th Standard' -> '12th';
    'Dropper', 'Repeater', 'Dropper Batch' -> 'dropper'. Anything else,
    including empty/None input, returns None."""
    if not raw:
        return None
    s = raw.strip()
    if not s:
        return None
    if _DROPPER_RE.search(s):
        return "dropper"
    if "12th" in s.lower() or _TWELFTH_RE.search(s):
        return "12th"
    if "11th" in s.lower() or _ELEVENTH_RE.search(s):
        return "11th"
    return None
