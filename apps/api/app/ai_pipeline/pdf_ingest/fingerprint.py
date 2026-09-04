"""Content-level duplicate fingerprint (plan §2/§6): "deterministic hash of
normalized question_text + options". `standard + subject` is explicitly NOT
a duplicate signal (plan §6) — this hashes actual content, nothing else.

Normalization only affects the HASH INPUT — it never touches the stored
question text itself (plan §0: never rewrite content).
"""

import hashlib
import re

_WHITESPACE_RE = re.compile(r"\s+")


def _normalize(text: str) -> str:
    return _WHITESPACE_RE.sub(" ", text.strip().lower())


def compute_fingerprint(stem_text: str, option_texts: list[str]) -> str:
    """Options are hashed in their given (printed) order, not sorted — two
    questions with the same content but shuffled option order are treated
    as distinct, matching the plan's literal "question_text + options"
    wording rather than inventing an order-invariance rule it doesn't ask
    for."""
    parts = [_normalize(stem_text)] + [_normalize(t) for t in option_texts]
    joined = "||".join(parts)
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()
