"""Per-question crop extraction — a provider chain, not a single strategy.

Audited before building (see Memory.md): the sample NEET paper is not
scanned and its diagrams are not missing — they're embedded raster images
that `doc.extract_image(xref)` corrupts because it skips SMask (soft-mask)
alpha compositing. `page.get_pixmap(clip=rect)` renders the same region
through the already-correct page-rendering path instead, sidestepping that
bug entirely and matching the original embedded resolution (verified: the
sample paper's own embedded images are ~300 DPI equivalent at their physical
size — QUESTION_CROP_DPI matches that).

Two different page patterns were found on the real sample paper, and both
matter for how candidates get assigned to questions:
- Dense pages (e.g. page 2): nearly every question — figure or not — is its
  own embedded image block (confirmed on a pure-text question, not just
  diagram-bearing ones). A page like this has as many candidates as
  questions.
- Sparse pages (e.g. pages 7, 8, 10, 12): only the question(s) that actually
  have a figure/table get an embedded image; everything else is real vector
  text with no embedded image at all. A page like this has as many
  candidates as figure-bearing questions, not total questions.
Neither count check is "better" — they're different real documents' worth
of structure in the same PDF. assign_question_crops tries both, in that
order, and only ever uses a match that's an EXACT count match against one of
these two well-defined universes — see its docstring for why partial/fuzzy
matching isn't used.

Modularity: CROP_PROVIDERS is an ordered list other extraction strategies
can be appended to later (e.g. a YOLOv8 detector for scanned pages or
vector-only diagrams — deliberately NOT built yet, per instruction: only
this interface). Each provider returns candidates for a page or None ("try
the next provider"); get_page_crop_candidates tries them in order and
assign_question_crops does the final per-question assignment + full_page
fallback. Nothing in workers/tasks.py needs to change if a provider is added
or reordered here.
"""

from dataclasses import dataclass
from typing import Callable, Literal, Protocol

import fitz

CropSource = Literal["embedded", "yolo", "full_page"]

# Filters out non-content artifacts (e.g. the sample paper's column-divider
# line, a 3pt-wide image) without filtering out real diagrams/question blocks.
MIN_CROP_DIMENSION_PT = 20.0

# Filters out the opposite defect, found on AITS-11 (2026-08-04): 4/180
# questions (all match_following, 4 different pages) got an "embedded" crop
# that was actually ~91% of the full page height (~10.7in of an ~11.7in
# page at 300 DPI) — a large embedded raster spanning 4-5 unrelated
# questions, not the intended single table. A legitimate single-question
# embedded image on a two-column page never gets remotely close to this;
# the tightest real match_following crops in the same dataset topped out
# under 30% of page height. Filtering these out here means they simply
# vanish from the candidate list, so the existing exact-count-match safety
# logic in assign_question_crops naturally falls back to full_page for
# that question — no new fallback path needed, same "safety-first, exact
# match only" design this module already uses for MIN_CROP_DIMENSION_PT.
MAX_CROP_HEIGHT_FRACTION_OF_PAGE = 0.5


class _FigureBearingQuestion(Protocol):
    """Structural type for whatever ExtractedQuestion-shaped object the
    caller has — avoids a hard dependency on app.ai_pipeline.schemas here."""

    has_figure: bool
    question_type: str


def _is_figure_bearing(q: _FigureBearingQuestion) -> bool:
    return q.has_figure or q.question_type in ("image_dependent", "match_following")


@dataclass(frozen=True)
class PageCropCandidates:
    """One page's crop candidates, already in reading order (top-to-bottom,
    left column then right column — the same order extractor.py's prompt
    already assumes for a two-column paper)."""

    crops: list[bytes]
    source: CropSource


def get_embedded_crop_candidates(pdf_bytes: bytes, page_number: int, dpi: int) -> PageCropCandidates | None:
    """The primary provider. Returns None (not an empty list) whenever this
    page isn't a good match — a scanned page has no embedded images at all;
    a page whose diagrams are native PDF vector art also has none — so a
    future fallback provider (YOLOv8) knows to take over for exactly those
    cases via the same None-means-try-next-provider contract.
    """
    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        page = doc[page_number - 1]
        images = page.get_images(full=True)
        if not images:
            return None

        page_width = page.rect.width
        max_crop_height = page.rect.height * MAX_CROP_HEIGHT_FRACTION_OF_PAGE
        midpoint = page_width / 2
        rects: list[fitz.Rect] = []
        for img in images:
            xref = img[0]
            img_rects = page.get_image_rects(xref)
            if not img_rects:
                continue
            rect = img_rects[0]
            if rect.width < MIN_CROP_DIMENSION_PT or rect.height < MIN_CROP_DIMENSION_PT:
                continue
            if rect.height > max_crop_height:
                continue
            rects.append(rect)

        if not rects:
            return None

        left = sorted((r for r in rects if r.x0 < midpoint), key=lambda r: r.y0)
        right = sorted((r for r in rects if r.x0 >= midpoint), key=lambda r: r.y0)
        ordered = left + right

        # Rendered via the page's own (already-correct) rendering path, not
        # extract_image() — see module docstring.
        crops = [page.get_pixmap(clip=rect, dpi=dpi).tobytes("png") for rect in ordered]
        return PageCropCandidates(crops=crops, source="embedded")


# Ordered provider chain. A future YOLOv8 provider gets appended here — e.g.
# `CROP_PROVIDERS.append(get_yolo_crop_candidates)` — with no changes needed
# anywhere else, since get_page_crop_candidates/assign_question_crops only
# know about this list, not any specific provider.
CROP_PROVIDERS: list[Callable[[bytes, int, int], PageCropCandidates | None]] = [
    get_embedded_crop_candidates,
]


def get_page_crop_candidates(pdf_bytes: bytes, page_number: int, dpi: int) -> PageCropCandidates | None:
    for provider in CROP_PROVIDERS:
        result = provider(pdf_bytes, page_number, dpi)
        if result is not None:
            return result
    return None


def assign_question_crops(
    pdf_bytes: bytes,
    page_number: int,
    dpi: int,
    questions: list[_FigureBearingQuestion],
    full_page_png: bytes,
) -> list[tuple[bytes, CropSource]]:
    """Returns exactly one (png_bytes, source) pair per question, in the same
    order `questions` came in.

    Safety-first, not best-effort: a candidate set is only used when its
    count is an EXACT match against one of two well-defined universes —
    every question on the page (dense pages), or just the figure-bearing
    ones (sparse pages, matched only into those questions' slots — see
    module docstring). Anything else (a stray unfiltered artifact, a
    multi-part question spanning two blocks, a genuine partial mismatch)
    falls back to the full page for every question on that page rather than
    risk assigning the wrong diagram to the wrong question — a silently
    wrong crop is worse than the already-proven-safe full-page default.
    """
    n = len(questions)
    fallback = [(full_page_png, "full_page")] * n

    candidates = get_page_crop_candidates(pdf_bytes, page_number, dpi)
    if candidates is None:
        return fallback

    if len(candidates.crops) == n:
        return [(crop, candidates.source) for crop in candidates.crops]

    figure_indices = [i for i, q in enumerate(questions) if _is_figure_bearing(q)]
    if figure_indices and len(candidates.crops) == len(figure_indices):
        result = list(fallback)
        for idx, crop in zip(figure_indices, candidates.crops):
            result[idx] = (crop, candidates.source)
        return result

    return fallback
