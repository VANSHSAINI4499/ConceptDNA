"""Level 2 of the independent-verification pipeline: symbolic equivalence
checking, no AI call. Deliberately conservative — a hand-written LaTeX
fragment -> sympy converter scoped to this bank's actual vocabulary
(`\\frac{}{}`, `\\sqrt{}`, `^` exponents, `\\times`/`\\cdot`, basic Greek
letters, `\\text{}` unit annotations, implicit coefficient*variable
multiplication like "9M^2"), not a general-purpose LaTeX grammar. Anything
outside that vocabulary — or anything that fails to parse for any reason —
returns `checked=False` rather than guessing, per instruction: "Do NOT use
symbolic verification when the expression cannot be parsed safely."

This is what would have caught the real Kc bug: a solver deriving
"9M^2/28" and a stored option "M^2/7" are NOT symbolically equal
(their difference doesn't simplify to zero), so this module would flag the
mismatch mathematically — no string matching, no trusting either side.

`\text{...}` handling (added after the first sample audit found this
suppressing coverage on common unit-bearing answers like "4.50\text{ J}"):
only a narrow, letter-only "unit token" (J, N, kJ, m/s, ...) is recognized
and stripped — never arbitrary prose. A `\text{}` with unsafe content
(punctuation, digits, multiple words — e.g. a chemical state annotation
like "(aq.)") makes the whole expression unparseable, same as any other
unrecognized construct. Two expressions are only compared numerically when
their units are identical (or both absent) — a genuine unit MISMATCH
(e.g. "100 J" vs "100 kJ", off by 1000x) is never silently equated, and a
unit the checker can't relate (different units on the two sides) is simply
not compared, not guessed — falls through to the AI verifier instead.
"""

import logging
import re
from dataclasses import dataclass, field

import sympy
from sympy.parsing.sympy_parser import (
    implicit_multiplication_application,
    standard_transformations,
)

logger = logging.getLogger("conceptdna.deterministic_verifier")

_TRANSFORMATIONS = standard_transformations + (implicit_multiplication_application,)

_FRAC_RE = re.compile(r"\\frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}")
_SQRT_RE = re.compile(r"\\sqrt\s*\{([^{}]*)\}")
_BRACED_EXPONENT_RE = re.compile(r"\^\s*\{([^{}]*)\}")
_BARE_EXPONENT_RE = re.compile(r"\^\s*([A-Za-z0-9])")
_GREEK_CMD_RE = re.compile(r"\\(alpha|beta|gamma|delta|theta|lambda|mu|omega|pi|sigma|phi)\b")
_TEXT_RE = re.compile(r"\\text\s*\{([^{}]*)\}")

# A "safe" \text{} payload: a short, letter-only unit token (plus the
# degree/ohm signs and '/', '-' for compound units like "m/s", "kg-m").
# Anything else — punctuation, digits, parentheses, multiple words — is
# NOT a unit annotation we understand, so the whole expression is rejected
# rather than guessed at (e.g. "\text{ (aq.) }" must never be silently
# stripped to nothing).
_SAFE_UNIT_RE = re.compile(r"^[A-Za-z\u00b0\u03a9/\-\s]{1,10}$")

# Only these LaTeX commands are understood — anything else in the input
# means "don't guess, bail out". Checked BEFORE any substitution.
_ALLOWED_COMMANDS_RE = re.compile(r"\\([a-zA-Z]+)")
_KNOWN_COMMANDS = {
    "frac", "sqrt", "times", "cdot", "left", "right", "text",
    "alpha", "beta", "gamma", "delta", "theta", "lambda", "mu", "omega", "pi", "sigma", "phi",
}
# Reserved sympy names — never treated as a free variable even if a token
# with this exact spelling appears (e.g. a question literally using "E" for
# energy or "I" for current would otherwise silently collide with sympy's
# Euler's-number/imaginary-unit constants and produce a wrong comparison).
_RESERVED_NAMES = {"sqrt", "pi", "sin", "cos", "tan", "log", "exp", "E", "I", "S", "N", "O", "Q", "C", "beta", "gamma"}
_IDENTIFIER_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]*")


def _extract_unit(s: str) -> tuple[str, str | None] | None:
    """Strips every `\\text{...}` block in `s`, but only when every one is a
    safe unit token AND they all agree with each other (a single
    expression using two different unit words would be internally
    inconsistent, not something to guess about). Returns
    (text_with_units_removed, normalized_unit_or_None), or None if any
    `\\text{}` block isn't a safe, consistent unit annotation."""
    blocks = _TEXT_RE.findall(s)
    if not blocks:
        return s, None
    units: set[str] = set()
    for block in blocks:
        cleaned = block.strip()
        if not cleaned:
            continue  # \text{} / \text{ } carries no unit info — fine to drop
        if not _SAFE_UNIT_RE.match(cleaned):
            return None
        units.add(cleaned.lower().replace(" ", ""))
    if len(units) > 1:
        return None  # e.g. "...\text{J} ... \text{N}..." in one expression
    return _TEXT_RE.sub("", s), (next(iter(units)) if units else None)


def _latex_to_sympy_string(raw: str) -> tuple[str, str | None] | None:
    """Returns (sympy-parseable plain-math string, unit-or-None), or None
    if `raw` uses any LaTeX construct outside the small allow-listed
    vocabulary — never a best-effort guess."""
    if not raw or not raw.strip():
        return None
    s = raw.strip()

    for cmd in _ALLOWED_COMMANDS_RE.findall(s):
        if cmd not in _KNOWN_COMMANDS:
            return None

    # Pure prose ("Deoxyribose") is technically a valid bare sympy Symbol —
    # that's an accident of sympy's parser, not genuine math verification.
    # Require an actual mathematical signal (a digit, an operator, or a
    # recognized LaTeX math command) unless the token is short enough to
    # plausibly BE a bare variable name (e.g. a one-letter answer "M").
    has_math_signal = bool(re.search(r"[0-9+\-*/^]", s)) or any(
        tok in s for tok in ("\\frac", "\\sqrt", "\\times", "\\cdot")
    )
    if not has_math_signal and len(re.sub(r"\s+", "", s)) > 3:
        return None

    extracted = _extract_unit(s)
    if extracted is None:
        return None
    s, unit = extracted

    s = s.replace("\\left", "").replace("\\right", "")

    # \frac{a}{b} -> (a)/(b), applied repeatedly for nested fractions.
    for _ in range(5):
        new_s = _FRAC_RE.sub(r"((\1)/(\2))", s)
        if new_s == s:
            break
        s = new_s
    if "\\frac" in s:
        return None  # malformed/unbalanced braces — never guess

    for _ in range(5):
        new_s = _SQRT_RE.sub(r"sqrt(\1)", s)
        if new_s == s:
            break
        s = new_s
    if "\\sqrt" in s:
        return None

    s = _GREEK_CMD_RE.sub(r"\1", s)
    s = s.replace("\\times", "*").replace("\\cdot", "*")

    s = _BRACED_EXPONENT_RE.sub(r"**(\1)", s)
    s = _BARE_EXPONENT_RE.sub(r"**\1", s)

    if "{" in s or "}" in s or "\\" in s:
        return None  # something wasn't handled — bail rather than guess
    if not s.strip():
        return None  # e.g. the whole thing was just a \text{} unit label

    return s, unit


@dataclass
class DeterministicCheckResult:
    checked: bool
    method: str
    matched_option_order_index: int | None = None
    unparseable_option_order_indices: list[int] = field(default_factory=list)


def verify_deterministic(
    derived_answer: str, options: list[tuple[int, str]]
) -> DeterministicCheckResult:
    """Symbolically compares `derived_answer` (the solver's own re-derived
    result, in LaTeX-ish form) against every option's content, looking for
    exactly one option it's algebraically identical to.

    `options` is a list of (order_index, content) pairs. Returns
    `checked=False` whenever the derived answer itself can't be safely
    parsed, or when parsing succeeded but nothing could actually be
    compared (e.g. every option's unit disagrees with the derived answer's
    — see module docstring: a unit mismatch is never silently equated).
    Options that individually fail to parse — or whose unit doesn't match
    the derived answer's — are listed in `unparseable_option_order_indices`
    but don't block checking the ones that do compare safely.
    """
    derived_parsed = _latex_to_sympy_string(derived_answer)
    if derived_parsed is None:
        return DeterministicCheckResult(checked=False, method="sympy_symbolic_equality")
    derived_str, derived_unit = derived_parsed

    # One shared symbol table across the derived answer AND every option, so
    # "M" in the derived answer and "M" in an option resolve to the exact
    # same sympy Symbol — required for equals() to mean anything.
    all_candidate_strings = [derived_str]
    parsed_options: dict[int, tuple[str, str | None]] = {}
    for order_index, content in options:
        parsed = _latex_to_sympy_string(content)
        if parsed is not None:
            parsed_options[order_index] = parsed
            all_candidate_strings.append(parsed[0])

    symbol_names: set[str] = set()
    for candidate in all_candidate_strings:
        for token in _IDENTIFIER_RE.findall(candidate):
            if token not in _RESERVED_NAMES:
                symbol_names.add(token)
    local_dict = {name: sympy.Symbol(name) for name in symbol_names}

    try:
        derived_expr = sympy.parsing.sympy_parser.parse_expr(
            derived_str, local_dict=local_dict, transformations=_TRANSFORMATIONS, evaluate=True
        )
    except Exception:
        logger.debug("Could not parse derived answer %r as a sympy expression", derived_answer)
        return DeterministicCheckResult(checked=False, method="sympy_symbolic_equality")

    matched: list[int] = []
    unparseable: list[int] = []
    compared_count = 0
    for order_index, content in options:
        entry = parsed_options.get(order_index)
        if entry is None:
            unparseable.append(order_index)
            continue
        option_str, option_unit = entry
        if option_unit != derived_unit:
            # Different (or one-sided) units — not a "the option is broken"
            # case, just not something this checker will convert/compare.
            # Never guess equality across units; leave it for the AI
            # verifier instead.
            unparseable.append(order_index)
            continue
        compared_count += 1
        try:
            option_expr = sympy.parsing.sympy_parser.parse_expr(
                option_str, local_dict=local_dict, transformations=_TRANSFORMATIONS, evaluate=True
            )
            diff = sympy.simplify(derived_expr - option_expr)
            is_equal = diff == 0
        except Exception:
            unparseable.append(order_index)
            compared_count -= 1
            continue
        if is_equal:
            matched.append(order_index)

    if compared_count == 0:
        # Nothing was actually safely comparable (all unparseable and/or
        # unit-mismatched) — genuinely inconclusive, not "no match found".
        return DeterministicCheckResult(
            checked=False, method="sympy_symbolic_equality", unparseable_option_order_indices=unparseable
        )

    return DeterministicCheckResult(
        checked=True,
        method="sympy_symbolic_equality",
        matched_option_order_index=matched[0] if len(matched) == 1 else None,
        unparseable_option_order_indices=unparseable,
    )
