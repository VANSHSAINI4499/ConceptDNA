"""One content check, used at both ends of a question's lifecycle:

  * ingestion (vision_recovery.py) — decides which freshly parsed questions
    need a vision re-read, and whether the re-read actually came back clean;
  * approval (admin approve / bulk-approve) — refuses to make a question
    student-visible while its CURRENT stored text still looks corrupted,
    regardless of how it got that way (ingest, manual edit, legacy row).

Checking at approval time, not just at ingest, is the point: every one of
the corrupted questions found in the live bank had already been approved,
because no approval path ever looked at the text itself.
"""

from collections.abc import Iterable

from app.ai_pipeline.pdf_ingest.corruption_detectors import classify_equation_corruption, has_pua


def _is_vertically_fragmented(text: str) -> bool:
    """Raw text-layer output only (stored text has line wraps collapsed):
    an equation-editor object comes out one symbol per line — "cos\\nsin\\n
    =\\n+\\nF\\nA\\nBx..." (real case: fixture Q2's stem, which no
    token-level signal caught because the sentence around it is normal
    English). Needs several lines so a short single-line option like "5 N"
    never qualifies. Three is enough: a stacked fraction in an option is
    exactly three lines ("2\\n1 cm\\nn" for 1/n^2 cm, fixture Q30 — shipped
    garbled inside a "recovered" question while the floor was four).
    Measured on all 15 live papers' raw text (11,595 fields): lowering the
    floor to three adds 41 flags, every one a real stacked fraction,
    subscript or formula, and no false positives."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if len(lines) < 3:
        return False
    return sum(1 for ln in lines if len(ln) <= 3) / len(lines) >= 0.5


def field_corruption(text: str | None) -> str | None:
    """Signal name if this one field looks corrupted, else None."""
    if not text:
        return None
    if has_pua(text):
        return "pua_glyph"
    if _is_vertically_fragmented(text):
        return "fragmented_layout"
    return classify_equation_corruption(text)


def content_corruption_reasons(stem: str | None, options: Iterable[tuple[int, str | None]]) -> list[str]:
    """Human-readable reasons, one per corrupted field; empty means clean.
    `options` is (order_index, text) pairs so reasons name the real option."""
    reasons = []
    signal = field_corruption(stem)
    if signal:
        reasons.append(f"stem looks corrupted ({signal})")
    for order_index, text in options:
        signal = field_corruption(text)
        if signal:
            reasons.append(f"option {order_index} looks corrupted ({signal})")
    return reasons
