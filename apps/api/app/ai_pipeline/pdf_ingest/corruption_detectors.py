"""Shared corruption-detection predicates for stem_text/options.content,
used by both scripts/detect_equation_corruption.py (diagnostic only) and
scripts/vision_recover_stem_options.py (the actual vision-recovery flow).
Kept in one place so a calibration change to either detector fixes both
callers at once instead of drifting apart.

Two independent corruption classes, found to never overlap in practice:

  * PUA — a symbol-font glyph substituted with a Private-Use-Area codepoint
    with no recoverable meaning (has_pua).
  * EQUATION — the symbol was dropped entirely (no PUA codepoint at all),
    leaving plain ASCII "token salad": bare digits, 1-3 letter fragments,
    standalone operators, or a chemical subscript number printed before its
    element instead of after it (classify_equation_corruption).
"""

import re

# Same three Private-Use-Area ranges text_quality.py's corruption detector
# uses — BMP PUA plus the two supplementary PUA planes.
_PUA_RE = re.compile("[\uE000-\uF8FF\U000F0000-\U000FFFFD\U00100000-\U0010FFFD]")

_STOPWORDS = {
    "a", "an", "the", "is", "are", "of", "in", "on", "at", "to", "and", "or",
    "only", "none", "both", "all", "not", "can", "will", "than", "from",
    "for", "by", "as", "which", "correct", "incorrect", "above", "below",
    "these", "this", "that", "with", "statement", "statements", "list",
}

_INT_RE = re.compile(r"^[0-9]+(\.[0-9]+)?$")
_OP_RE = re.compile(r"^[+\-=×÷±/]+$")
_SHORT_ALPHA_RE = re.compile(r"^[A-Za-z]+$")

# A bare "<number> <unit>" answer (e.g. "5 N", "28 u", "2 cm", "10 V") is
# completely normal NEET-MCQ content, not corruption. Excluded whenever a
# token is one of these (SI/physics/chem units actually seen in this
# question bank).
_UNIT_TOKENS = {
    "N", "V", "A", "W", "J", "C", "K", "m", "s", "g", "u", "T", "F", "H", "S",
    "kg", "cm", "mm", "km", "Hz", "Pa", "rad", "mol", "ml", "nm", "pm", "eV",
    "atm", "bar", "min", "cal", "erg", "ppm", "kJ", "kcal", "amu", "sec",
    "ohm", "Wb", "lx", "lm", "Å", "M", "L",
    # micro-prefixed units, in both the Greek mu and the micro-sign
    # codepoints PDFs use (real false positive: Q94 "1 - 2 μm.").
    "μm", "µm", "μs", "µs", "μg", "µg", "μL", "µL", "Ω", "kΩ", "mL",
}

# One or more bare leading integers (a subscript that printed before its
# element instead of after) followed by a short Capitalized formula-looking
# token, optionally with a trailing charge sign — e.g. "5 PCl", "2 7 Cl O",
# "4 AsH +", "3 NO-". Requires the formula token to be at least 2 characters
# (excludes bare unit symbols like "N", "V").
_LEADING_SUBSCRIPT_FORMULA_RE = re.compile(
    r"^\s*[0-9]+(\s+[0-9]+)*\s+([A-Z][A-Za-z]{1,3}[0-9]*)\s*[-+]?\s*"
    r"([A-Z][A-Za-z]{0,3})?\s*[-+]?\s*$"
)

# The two signals above require the WHOLE field to be just the corrupted
# formula. Real stems instead embed the same corruption inside an otherwise
# normal English sentence — e.g. "Among 2 2 2 CaH ,BeH ,BaH , the order of
# ionic character is;" — where the stopword guard in _token_salad
# (correctly) refuses to flag a full sentence, and the ^...$ anchors above
# never match a substring. Two narrow, search-based (not full-match)
# signals for that case, found against a real PDF upload (questions 48, 69,
# 72 of the same paper) where the options alone looked fine but the stem
# didn't:
#   * 3+ consecutive bare-digit tokens, found together anywhere in the
#     text ("2 2 2", "2 3 4 3 2") — ordinary English essentially never
#     strings together 3 bare numbers with nothing else between them.
#   * 2+ separate occurrences of "digit(s) immediately followed by a
#     Capitalized 2-4-letter token" in the same text ("4 XeF ... 4 SF ...
#     4 SiF") — a single such substring could coincidentally be a
#     reference number before a capitalized word, but seeing the same
#     shape repeat is the actual corruption signature, not coincidence.
_CONSECUTIVE_DIGITS_RE = re.compile(r"\b[0-9]+(?:\s+[0-9]+){2,}\b")
_INLINE_DIGIT_FORMULA_RE = re.compile(r"\b[0-9]+\s+[A-Z][A-Za-z]{1,3}[0-9]*\b")

# Real false positive (Q85): electron-shell notation legitimately writes
# "K L M N 2 8 11 2" (shell letters, then each shell's electron count) —
# exactly a run of bare digits, but not corruption. Narrow to the specific
# shape: 2+ consecutive single-letter shell labels (K/L/M/N/O/P/Q, the only
# letters ever used this way) immediately followed by the digit run.
_SHELL_NOTATION_RE = re.compile(
    r"\b(?:K|L|M|N|O|P|Q)(?:\s+(?:K|L|M|N|O|P|Q)){1,}\s+[0-9]+(?:\s+[0-9]+){1,}\b"
)


def has_pua(text: str) -> bool:
    return bool(_PUA_RE.search(text or ""))


def _is_fragment_token(tok: str) -> bool:
    stripped = tok.strip("()")
    if stripped == "":
        return True  # bare "(" or ")"
    if _INT_RE.match(stripped):
        return True
    if _OP_RE.match(stripped):
        return True
    if len(stripped) <= 3 and _SHORT_ALPHA_RE.match(stripped):
        return True
    return False


# A genetics cross like "TT × Tt" or "AaBb × aabb" is exactly 3 whitespace
# tokens — genotype, a bare "×"/"x" operator, genotype — which is also
# exactly the shape _is_fragment_token flags as salad (short all-letter
# tokens + a bare operator, ratio 1.0, no stopwords). Found as a real false
# positive (Q125, a test-cross question: "TT × Tt" / "Tt × tt" / etc. were
# already correct — nothing to recover). A genotype token is letters only,
# each an allele letter possibly doubled-case (Aa, TT, aabb, AaBb...), so
# this only exempts that narrow shape, not any 3-token letters-op-letters
# string in general.
_GENOTYPE_RE = re.compile(r"^[A-Za-z]{1,8}$")


def _is_genotype_cross(tokens: list[str]) -> bool:
    if len(tokens) != 3:
        return False
    left, op, right = tokens
    return op in ("×", "x", "X") and bool(_GENOTYPE_RE.match(left)) and bool(_GENOTYPE_RE.match(right))


# A short variable-value statement like "e = 0" or "a = g" — exactly 3
# tokens, a short variable name, a bare "=", and either a number or another
# short variable — is a complete, correct physics/chem answer, not
# corruption. Found as a real false positive (Q13: "e = 0", the coefficient
# of restitution for a perfectly inelastic collision — already correct).
# Scoped to the same narrow 3-token shape as the genotype-cross exemption
# above, not a general relaxation of token_salad.
_VARIABLE_RE = re.compile(r"^[A-Za-z][A-Za-z0-9]{0,3}$")
_VALUE_RE = re.compile(r"^-?[0-9]+(\.[0-9]+)?$")


def _is_variable_equation(tokens: list[str]) -> bool:
    if len(tokens) != 3:
        return False
    left, op, right = tokens
    if op != "=":
        return False
    if not _VARIABLE_RE.match(left):
        return False
    return bool(_VALUE_RE.match(right)) or bool(_VARIABLE_RE.match(right))


# "P - Q", "A – B": two letter tokens joined by a dash — a correct option
# (real false positives once stored text had "–" normalised to "-"). Same
# narrow 3-token shape as the two exemptions above.
_DASH_OPS = ("-", "–", "−")


def _is_dash_pair(tokens: list[str]) -> bool:
    if len(tokens) != 3:
        return False
    left, op, right = tokens
    return op in _DASH_OPS and bool(_GENOTYPE_RE.match(left)) and bool(_GENOTYPE_RE.match(right))


# A real word (4+ letters, at least 3 of them a lowercase run: "Conc",
# "micrometer") never survives equation-editor corruption, which leaves
# only symbols and 1-3 letter fragments. Real false positives:
# "Zn - Hg/Conc. HCl", "10 - 15 micrometer.". Checked against every stem
# and option in the 15 stored papers plus the live bank (12,606 texts):
# it unflags 5 of 196 token_salad hits, all correct text. Capitalised
# formula runs like "COCl" have no lowercase run of 3, so they still count.
_WORD_RE = re.compile(r"[A-Za-z]?[a-z]{3,}")


def _has_real_word(tokens: list[str]) -> bool:
    return any(
        len(part) >= 4 and _WORD_RE.fullmatch(part)
        for t in tokens
        for part in re.split(r"[^A-Za-z]+", t)
    )


def _token_salad(text: str) -> bool:
    tokens = text.split()
    if len(tokens) < 3:
        return False  # a bare "<number> <unit>" pair is normal, not salad
    if _is_genotype_cross(tokens) or _is_variable_equation(tokens) or _is_dash_pair(tokens):
        return False
    if _has_real_word(tokens):
        return False
    if any(t.strip(".,?!()").lower() in _STOPWORDS for t in tokens):
        return False
    if any(t.strip(".,;:") in _UNIT_TOKENS for t in tokens):
        return False  # a unit token anywhere means this is a real quantity, not salad
    if any(_INTACT_FORMULA_RE.match(t.strip(".,;:()")) for t in tokens):
        return False
    fragment_ratio = sum(1 for t in tokens if _is_fragment_token(t)) / len(tokens)
    return fragment_ratio >= 0.75


# A formula token whose subscript digits are still attached to their atoms
# ("CH2", "C6H5", "H2SO4") is exactly what corruption destroys — the
# corrupted form prints those digits as separate tokens. Real false positive
# this exempts: "R - CH2 - X", a correct condensed formula where the hyphens
# are bonds.
_INTACT_FORMULA_RE = re.compile(r"^(?=[A-Za-z]*\d)(?:[A-Z][a-z]?\d*){2,}$")


def classify_equation_corruption(text: str) -> str | None:
    """Returns a signal name ('empty_parens' / 'leading_subscript_formula' /
    'token_salad' / 'consecutive_digits' / 'inline_digit_formula') if `text`
    looks like PUA-free equation-editor corruption, else None. Never matches
    text that also has PUA — that's has_pua's job, and the two detectors
    are kept non-overlapping by convention (callers should check has_pua
    first and skip this if it already matched)."""
    if not text or not text.strip():
        return None
    if "( )" in text:
        return "empty_parens"
    m = _LEADING_SUBSCRIPT_FORMULA_RE.match(text.strip())
    if m and not any(g in _UNIT_TOKENS for g in m.groups() if g):
        return "leading_subscript_formula"
    if _token_salad(text):
        return "token_salad"
    if _SHELL_NOTATION_RE.search(text):
        pass  # legitimate electron-shell notation, not corruption
    elif _CONSECUTIVE_DIGITS_RE.search(text):
        return "consecutive_digits"
    if len(_INLINE_DIGIT_FORMULA_RE.findall(text)) >= 2:
        return "inline_digit_formula"
    return None


def has_equation_corruption(text: str) -> bool:
    return classify_equation_corruption(text) is not None
