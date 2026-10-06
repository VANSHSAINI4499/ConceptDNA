"""Ingestion quality gate: runs between text-layer parsing and mapping.

The PDF text layer cannot represent equation-editor content — radicals,
fraction bars and sub/superscripts come out as Private-Use-Area glyphs or
as scrambled bare tokens ("( ) 1 2 mg h h +", "2 7 Cl O"). Before this
stage existed, those questions were persisted as-is and later approved.

For every parsed question whose stem or options look corrupted
(content_quality.py), the page it sits on is rendered and re-read by a
vision model, and the corrupted fields are replaced from that read — but
only when the re-read passes every guard below. A question that can't be
recovered is never silently kept clean-looking: it is marked needs_review
with the specific reasons, which also lowers its confidence in mapping.

Guards (each one a real failure mode seen while repairing the live bank):
  * one vision read per distinct page; an empty read counts as a failure
    and the router moves on to the next key/model (a page can come back as
    a valid but empty question list on one call and full on the next);
  * the question number must appear on its recorded page;
  * option count must match exactly, and options are matched by POSITION
    (vision order_index is 0-based, parsed is 1-based);
  * a read that moved content into structured_data (e.g. a match-the-
    following list) is rejected — stem_text has nowhere to hold it, so
    applying it would trade a garbled-but-complete stem for a clean-but-
    incomplete one;
  * an option the model typed as "image" carries a description of a graph,
    not its text, so it never replaces a text option;
  * every replaced field must keep exactly the same digits as the text
    layer (any order) — corruption reorders digits but never invents or
    loses them, so a digit change is a vision misread (see _choose);
  * the replacement text must itself pass the same content check and
    text_quality.assess — a recovery that is still corrupted is a failure.

Fields a detector flagged are always taken from the vision read. Fields
that looked clean are taken from it only when both readings say the same
thing (see _choose), which fixes corruption the detectors missed without
ever letting a vision misread overwrite good text. Nothing here touches
answers, subject or explanations.
"""

import dataclasses
import logging
import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from difflib import SequenceMatcher

from app.ai_pipeline.pdf_ingest.content_quality import content_corruption_reasons, field_corruption
from app.ai_pipeline.pdf_ingest.question_parser import ParsedOption, ParsedQuestion
from app.ai_pipeline.pdf_ingest.text_quality import assess
from app.ai_pipeline.renderer import render_page
from app.ai_pipeline.schemas import ExtractedQuestion, PageExtraction

logger = logging.getLogger(__name__)

PageReader = Callable[[bytes, int], PageExtraction]


@dataclass(frozen=True)
class RecoverySummary:
    flagged: int
    recovered: int
    unrecovered: int
    pages_read: int
    page_failures: dict[int, str]

    def as_report(self) -> dict:
        return {
            "flagged": self.flagged,
            "recovered": self.recovered,
            "unrecovered": self.unrecovered,
            "pages_read": self.pages_read,
            "page_failures": {str(k): v for k, v in self.page_failures.items()},
        }


def default_page_reader(png_bytes: bytes, page_number: int) -> PageExtraction:
    from app.ai_pipeline.extractor import extract_page
    from app.core.config import get_settings

    settings = get_settings()
    extraction, model = extract_page(
        png_bytes, page_number,
        models=settings.gemini_recovery_models,
        require_questions=True,
        max_attempts=settings.vision_recovery_max_attempts,
        max_keys_per_model=settings.vision_recovery_keys_per_model,
    )
    logger.info("vision recovery: page %s read via %s", page_number, model)
    return extraction


def _read_page(read_page: PageReader, png: bytes, page_number: int) -> PageExtraction:
    """One read. Retrying is the router's job (default_page_reader routes
    model-first across every key and treats an empty read as a failure), so
    retrying here too would multiply the cost of an unreadable page."""
    try:
        extraction = read_page(png, page_number)
    except Exception as exc:  # any API/parse failure is reported, never fatal to the upload
        raise RuntimeError(f"{type(exc).__name__}: {exc}") from exc
    if not extraction.questions:
        raise RuntimeError("vision returned no questions for this page")
    return extraction


_LATEX_CMD_RE = re.compile(r"\\[a-zA-Z]+")
_NON_ALNUM_RE = re.compile(r"[^0-9a-z]")

# Minimum similarity for a vision field to replace a text-layer field that
# no detector flagged. Detectors have blind spots (real cases: fixture Q2's
# vertically fragmented stem, Q16's "2\n0.007m" for 0.007 m²), so once a
# question is known corrupted every field is taken from the vision read —
# but a field that looked clean is only replaced when the two readings say
# the same thing, so a vision misread can never overwrite good text.
_SAME_CONTENT_RATIO = 0.75


def _canonical(text: str) -> str:
    return _NON_ALNUM_RE.sub("", _LATEX_CMD_RE.sub("", text.lower()))


def _digits(text: str) -> Counter:
    return Counter(c for c in text if c.isdigit())


class _DigitMismatch(Exception):
    pass


_MINUS_RE = re.compile(r"[-−–]")
# A minus that is a SIGN (unary), not a hyphen/bond between two terms:
# preceded by start, space or an opening/operator character.
_SIGN_MINUS_RE = re.compile(r"(?:^|(?<=[\s({\[=^,:]))[-−–]")
_MARKDOWN_TABLE_RE = re.compile(r"\|\s*:?-{3,}")


def _invents_sign(text_layer: str, vision: str) -> bool:
    """Corruption moves a minus sign (it lands as a separate "−" token) but
    never deletes it. So a vision read that adds a sign to a field whose
    text layer has no minus at all is a misread. Real case: live
    0fc2e53b Q69, option 1 "1.66 × 10^24" read as "1.66 × 10^{-24}" — the
    same as option 2, and digit conservation can't see a sign change."""
    return not _MINUS_RE.search(text_layer) and bool(_SIGN_MINUS_RE.search(_LATEX_CMD_RE.sub(" ", vision)))


def _choose(text_layer: str, vision: str, label: str) -> str:
    """Digit conservation applies to every replacement. Text-layer
    corruption scrambles digit ORDER and drops SYMBOLS (radicals, fraction
    bars, brackets), but the digits themselves survive — verified on every
    recovery made from the live bank and fixture (e.g. "( ) 1 2 mg h h +" ->
    "mg(h_1 + h_2)", "(\\n)\\n3\\n4.04" -> "(4.04)^3"). A vision read whose
    digits differ is a misread, not a repair: real case, fixture Q70, where
    vision read 1s2,2s2 2px2,2py1,2pz1 as "...2p_x^1..." — a different
    configuration, and a different correct answer."""
    same_digits = _digits(text_layer) == _digits(vision)
    if field_corruption(text_layer):
        if _invents_sign(text_layer, vision):
            raise _DigitMismatch(f"vision re-read of {label} adds a minus sign the page doesn't have — likely a misread")
        if not same_digits:
            raise _DigitMismatch(
                f"vision re-read of {label} changes its numbers "
                f"(text layer digits {''.join(sorted(_digits(text_layer).elements()))}, "
                f"vision {''.join(sorted(_digits(vision).elements()))}) — likely a misread"
            )
        return vision
    a, b = _canonical(text_layer), _canonical(vision)
    if a and b and same_digits and not _invents_sign(text_layer, vision) and SequenceMatcher(None, a, b).ratio() >= _SAME_CONTENT_RATIO:
        return vision
    return text_layer


def _try_recover(pq: ParsedQuestion, eq: ExtractedQuestion | None) -> tuple[ParsedQuestion | None, str | None]:
    """Returns (recovered question, None) or (None, failure reason)."""
    if eq is None:
        return None, f"vision re-read did not return question {pq.question_number} on page {pq.source_page}"
    if len(eq.options) != len(pq.options):
        return None, f"vision re-read found {len(eq.options)} options, parsed text has {len(pq.options)}"
    if eq.structured_data:
        return None, "vision re-read moved content into structured data (e.g. a match list); needs manual review"
    # The student UI renders LaTeX, not Markdown: a table comes out as raw
    # "| :--- |" (real case: live e8859dee Q178's gas-pressure table).
    if any(_MARKDOWN_TABLE_RE.search(t) for t in [eq.stem_text] + [o.content for o in eq.options]):
        return None, "vision re-read returned a Markdown table, which the student view can't render"

    try:
        new_stem = _choose(pq.stem_text, eq.stem_text, "the stem")

        old_sorted = sorted(pq.options, key=lambda o: o.order_index)
        new_sorted = sorted(eq.options, key=lambda o: o.order_index)
        new_options: list[ParsedOption] = []
        for old, new in zip(old_sorted, new_sorted):
            if new.option_type == "image":
                if field_corruption(old.text):
                    return None, f"option {old.order_index} is a graphic in the vision re-read; it has no text form"
                new_options.append(old)
                continue
            text = _choose(old.text, new.content, f"option {old.order_index}")
            new_options.append(ParsedOption(order_index=old.order_index, text=text))
    except _DigitMismatch as exc:
        return None, str(exc)

    # Two options must never become the same answer (see _invents_sign's
    # real case, where option 1 turned into a copy of option 2).
    canon = [_canonical(o.text) for o in new_options]
    if len(set(canon)) < len(canon) and len(set(_canonical(o.text) for o in old_sorted)) == len(old_sorted):
        return None, "vision re-read makes two options identical — likely a misread"

    still_bad = content_corruption_reasons(new_stem, [(o.order_index, o.text) for o in new_options])
    if still_bad:
        return None, "vision re-read is still corrupted: " + "; ".join(still_bad)
    quality = assess(new_stem + " " + " ".join(o.text for o in new_options))
    if not quality.trusted:
        return None, "vision re-read failed text quality: " + "; ".join(quality.reasons)

    return dataclasses.replace(pq, stem_text=new_stem, options=new_options, content_source="vision_recovered"), None


def recover_corrupted_questions(
    questions: list[ParsedQuestion],
    question_pdf_bytes: bytes,
    *,
    read_page: PageReader | None = None,
    dpi: int = 300,
) -> tuple[list[ParsedQuestion], RecoverySummary]:
    corruption = {
        q.question_number: content_corruption_reasons(q.stem_text, [(o.order_index, o.text) for o in q.options])
        for q in questions
    }
    flagged_numbers = {n for n, reasons in corruption.items() if reasons}
    if not flagged_numbers:
        return questions, RecoverySummary(0, 0, 0, 0, {})

    # Detection always runs; the vision re-read only when a reader is
    # supplied (the production ingestion job passes default_page_reader).
    # Without one, flagged questions still come out needs_review — corrupted
    # text is never passed through looking clean.
    pages = sorted({q.source_page for q in questions if q.question_number in flagged_numbers})
    page_reads: dict[int, dict[int, ExtractedQuestion]] = {}
    page_failures: dict[int, str] = {}
    for page in pages:
        if read_page is None:
            page_failures[page] = "vision recovery not enabled for this run"
            continue
        try:
            png = render_page(question_pdf_bytes, page, dpi=dpi).png_bytes
            extraction = _read_page(read_page, png, page)
            page_reads[page] = {eq.source_question_number: eq for eq in extraction.questions}
        except Exception as exc:
            page_failures[page] = str(exc)
            logger.warning("vision recovery: page %s failed: %s", page, exc)

    result: list[ParsedQuestion] = []
    recovered = unrecovered = 0
    for pq in questions:
        if pq.question_number not in flagged_numbers:
            result.append(pq)
            continue
        if pq.source_page in page_failures:
            fixed, failure = None, f"vision re-read of page {pq.source_page} failed: {page_failures[pq.source_page]}"
        else:
            fixed, failure = _try_recover(pq, page_reads.get(pq.source_page, {}).get(pq.question_number))
        if fixed is not None:
            recovered += 1
            result.append(fixed)
        else:
            unrecovered += 1
            result.append(
                dataclasses.replace(
                    pq,
                    needs_review=True,
                    review_reasons=[*pq.review_reasons, *corruption[pq.question_number], failure],
                )
            )

    return result, RecoverySummary(
        flagged=len(flagged_numbers),
        recovered=recovered,
        unrecovered=unrecovered,
        pages_read=len(page_reads),
        page_failures=page_failures,
    )
