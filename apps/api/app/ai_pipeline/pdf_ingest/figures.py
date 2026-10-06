"""Finds each question's figure (diagram, graph, circuit, structure, table)
on its page so it can be shown to students as an image.

The text layer carries no figures at all, and on these papers figures are
almost all VECTOR line art, not embedded images (one real page: 271 drawing
operations, 2 images — one of them the watermark). So a figure is found
geometrically:

  1. drawing operations are clustered by proximity; a cluster is a figure
     only if it is reasonably large in both directions and made of several
     strokes — a fraction bar (one stroke, height 0) or the column divider
     (one stroke, 1pt wide) never qualifies;
  2. a cluster dominated by text with few strokes is an equation, not a
     figure (real case: Q20's options, two large radical expressions —
     15-20 words over 7-12 strokes; real figures carry 0-4 words). Tables
     are the exception: lots of words, but their strokes form a grid, and
     a table image is exactly what a flattened "Match List-I/List-II"
     question needs;
  3. embedded images count too, except tiny equation glyph images and the
     watermark (same image repeated across pages, or a large page share);
  4. each figure is assigned to a question in its column: to the question
     whose "N." line it vertically overlaps (real case: Q71's reaction
     scheme is drawn around its own number, starting ABOVE it — assigning
     by "below the number" gave its top half to Q70, a text-only question),
     otherwise to the nearest question above it; a figure at the top of the
     right column, above its first question, continues the left column's
     last question;
  5. each part is cropped at full column width (labels stay readable) over
     the vertical extent of that question's figures, with edges pulled back
     so they never slice a text line in half. Parts in both columns are
     stacked into one image.

A question with no qualifying figure gets none — never a guess.
"""

import io
import re
from dataclasses import dataclass

import fitz

# Size floor: small on purpose — real figures include a column of benzene
# rings ~33pt wide, a bar magnet 18pt wide, hexane skeletal formulas ~21pt
# tall. What actually separates figures from equations is drawing detail
# (path SEGMENTS: real figures measured 75-2277, an equation cluster 17-32,
# a fraction bar 1) and text density (below), not size.
MIN_FIGURE_SIDE_PT = 15.0
MIN_FIGURE_LONG_SIDE_PT = 30.0
MIN_FIGURE_SEGMENTS = 6
MAX_STROKE_PAGE_SHARE = 0.4
# Equation filter: measured equation clusters carry 15-20 words over 17-32
# segments; real figures 0-4 words over 75+ segments.
MAX_WORDS_PER_SEGMENT = 0.5
# A drawing at the same position on this many pages is page furniture
# (vector watermark, frame, rules), not content.
FURNITURE_MIN_PAGES = 3
FURNITURE_MIN_PAGE_SHARE = 0.3
MIN_GRID_SHARE = 0.6
MIN_IMAGE_DIMENSION_PT = 25.0
MIN_IMAGE_TILES = 4
WATERMARK_MIN_SIDE_PT = 150.0
QR_MIN_SIDE_PT = 30.0
QR_MAX_SIDE_PT = 90.0
QR_MIN_DARK_SHARE = 0.35
QR_MAX_DARK_SHARE = 0.6
INLINE_IMAGE_MAX_HEIGHT_PT = 40.0
INLINE_IMAGE_MAX_GAP_PT = 40.0
WATERMARK_MIN_PAGES = 3
WATERMARK_MAX_PAGE_SHARE = 0.15
CLUSTER_GAP_PT = 6.0
CROP_PADDING_PT = 6.0
COLUMN_MARGIN_PT = 4.0
PAGE_EDGE_BAND_PT = 20.0


@dataclass(frozen=True)
class QuestionFigure:
    question_number: int
    page_number: int
    # One rect per column the figure occupies, in reading order.
    rects: tuple[tuple[float, float, float, float], ...]


def _anchor_lines(page: fitz.Page, numbers: set[int], mid: float) -> dict[int, fitz.Rect]:
    """The line where each question starts: text beginning "N." at its
    column's left edge (inner numbered lists inside a stem sit further
    right)."""
    found: dict[int, fitz.Rect] = {}
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            text = "".join(span["text"] for span in line["spans"]).strip()
            m = re.match(r"^(\d{1,3})\.", text)
            if not m or int(m.group(1)) not in numbers:
                continue
            n, rect = int(m.group(1)), fitz.Rect(line["bbox"])
            if n not in found or rect.x0 < found[n].x0:
                found[n] = rect
    column_left: dict[int, float] = {}
    for rect in found.values():
        col = 0 if rect.x0 < mid else 1
        column_left[col] = min(column_left.get(col, rect.x0), rect.x0)
    return {n: r for n, r in found.items() if r.x0 - column_left[0 if r.x0 < mid else 1] < 15}


def _grow(r: fitz.Rect, by: float) -> fitz.Rect:
    return fitz.Rect(r.x0 - by, r.y0 - by, r.x1 + by, r.y1 + by)


def _cluster(rects: list[fitz.Rect]) -> list[tuple[fitz.Rect, list[int]]]:
    """Proximity clusters; returns (bbox, indices of member rects)."""
    groups: list[tuple[fitz.Rect, list[int]]] = []
    for i, r in enumerate(rects):
        box, members = fitz.Rect(r), [i]
        grown = _grow(r, CLUSTER_GAP_PT)
        keep = []
        for g_box, g_members in groups:
            if grown.intersects(g_box):
                box |= g_box
                members += g_members
            else:
                keep.append((g_box, g_members))
        groups = keep + [(box, members)]
    merged = True
    while merged:
        merged = False
        for i in range(len(groups)):
            grown = _grow(groups[i][0], CLUSTER_GAP_PT)
            for j in range(i + 1, len(groups)):
                if grown.intersects(groups[j][0]):
                    groups[i] = (groups[i][0] | groups[j][0], groups[i][1] + groups[j][1])
                    groups.pop(j)
                    merged = True
                    break
            if merged:
                break
    return groups


def _watermark_xrefs(doc: fitz.Document) -> set[int]:
    pages_by_xref: dict[int, int] = {}
    for page in doc:
        for xref in {info["xref"] for info in page.get_image_info(xrefs=True)}:
            pages_by_xref[xref] = pages_by_xref.get(xref, 0) + 1
    return {x for x, n in pages_by_xref.items() if n >= WATERMARK_MIN_PAGES}


def _drawing_key(rect: fitz.Rect) -> tuple[int, int, int, int]:
    return (round(rect.x0), round(rect.y0), round(rect.x1), round(rect.y1))


def _furniture_keys(doc: fitz.Document) -> set[tuple[int, int, int, int]]:
    """Drawings at the same position on many pages: a vector watermark
    (real case: a paper whose "PW" logo is drawn as curves in mid-page and
    merged with every nearby figure), page frames, rules."""
    pages_by_key: dict[tuple[int, int, int, int], int] = {}
    for page in doc:
        for key in {_drawing_key(fitz.Rect(d["rect"])) for d in page.get_drawings()}:
            pages_by_key[key] = pages_by_key.get(key, 0) + 1
    threshold = max(FURNITURE_MIN_PAGES, doc.page_count * FURNITURE_MIN_PAGE_SHARE)
    return {k for k, n in pages_by_key.items() if n >= threshold}


def _figure_boxes(page: fitz.Page, watermark_xrefs: set[int], furniture: set) -> list[fitz.Rect]:
    page_area = page.rect.width * page.rect.height
    mid = page.rect.width / 2
    top, bottom = page.rect.y0 + PAGE_EDGE_BAND_PT, page.rect.y1 - PAGE_EDGE_BAND_PT
    word_rects = [fitz.Rect(w[:4]) for w in page.get_text("words")]
    word_centers = [fitz.Point((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2) for r in word_rects]
    # Also drop single strokes spanning a large part of the page (frame,
    # column divider): anything they touch would merge into one page-sized
    # cluster (real case: a page border that swallowed every figure).
    drawings = [
        d
        for d in page.get_drawings()
        if _drawing_key(fitz.Rect(d["rect"])) not in furniture
        and fitz.Rect(d["rect"]).height <= page.rect.height * MAX_STROKE_PAGE_SHARE
        and fitz.Rect(d["rect"]).width <= page.rect.width * MAX_STROKE_PAGE_SHARE
    ]
    strokes = [fitz.Rect(d["rect"]) for d in drawings]
    boxes = []
    for box, members in _cluster(strokes):
        if box.x0 < mid - 2 < box.x1 and box.width > page.rect.width * 0.6:
            continue  # spans both columns: page furniture
        if box.y1 < top or box.y0 > bottom:
            continue
        segments = sum(len(drawings[i]["items"]) for i in members)
        # No "longest stroke" minimum on purpose: real figures can be drawn
        # entirely from short strokes (a dashed line of 9pt dashes; bond lines
        # of a structure) and dropping a real figure is worse than keeping a
        # rare harmless fragment of the same question's own content.
        if (
            min(box.width, box.height) < MIN_FIGURE_SIDE_PT
            or max(box.width, box.height) < MIN_FIGURE_LONG_SIDE_PT
            or segments < MIN_FIGURE_SEGMENTS
        ):
            continue
        words = sum(1 for p in word_centers if box.contains(p))
        grid = sum(1 for i in members if strokes[i].height < 1.0 or strokes[i].width < 1.0) / len(members)
        if words > MAX_WORDS_PER_SEGMENT * segments and grid < MIN_GRID_SHARE:
            continue  # an equation (fractions/radicals), not a figure
        boxes.append(box)
    # Images are clustered too: some papers draw a figure as a mosaic of tiny
    # raster tiles (real case: a capacitor diagram made of ~200 tiles of
    # 6x6pt). A cluster is a figure if it is one reasonably large image, or
    # several tiles adding up to figure size; a lone small inline image is
    # an equation glyph (real case: 45x19pt images inside option text).
    image_rects = [
        r
        for r in (
            fitz.Rect(info["bbox"])
            for info in page.get_image_info(xrefs=True)
            if info["xref"] not in watermark_xrefs
        )
        if r.width * r.height <= page_area * WATERMARK_MAX_PAGE_SHARE
        # A large image across the column divider is a watermark (real case:
        # a 268x264pt logo, under the area threshold); a two-column paper's
        # figures always sit inside one column.
        and not (r.x0 < mid - 10 and r.x1 > mid + 10 and min(r.width, r.height) >= WATERMARK_MIN_SIDE_PT)
        and not _is_qr_code(page, r)
        and not _is_inline_equation_image(r, word_rects, mid)
    ]
    for box, members in _cluster(image_rects):
        if min(box.width, box.height) < MIN_FIGURE_SIDE_PT or max(box.width, box.height) < MIN_FIGURE_LONG_SIDE_PT:
            continue
        # A figure is either one real raster image, or a mosaic of several
        # tiles. Two small inline equation images side by side are neither
        # (real case: "M = (50i) Am^2" rendered as two 44x19pt images).
        largest_member_side = max(min(image_rects[i].width, image_rects[i].height) for i in members)
        if len(members) >= MIN_IMAGE_TILES or largest_member_side >= MIN_IMAGE_DIMENSION_PT:
            boxes.append(box)
    return boxes


def _is_inline_equation_image(rect: fitz.Rect, word_rects: list[fitz.Rect], mid: float) -> bool:
    """Some papers render a whole inline equation as one raster image (real
    cases in three papers: "|A x B| = (A.B)/sqrt3", vector symbols with
    arrows). It sits ON a text line — words beside it at the same height —
    whereas a figure image stands on its own lines."""
    if rect.height >= INLINE_IMAGE_MAX_HEIGHT_PT:
        return False
    same_column = (lambda w: (w.x0 < mid) == (rect.x0 < mid))
    for w in word_rects:
        center_y = (w.y0 + w.y1) / 2
        if (
            rect.y0 <= center_y <= rect.y1
            and same_column(w)
            and not rect.intersects(w)
            and min(abs(w.x1 - rect.x0), abs(w.x0 - rect.x1)) <= INLINE_IMAGE_MAX_GAP_PT
        ):
            return True
    return False


def _is_qr_code(page: fitz.Page, rect: fitz.Rect) -> bool:
    """Promotional QR codes on a paper's last page (real case, five papers:
    attached to Q173-Q180 as if they were figures). Square, small, and about
    half dark — measured 46-48% dark; real diagrams are 3-9% dark, and the
    darkest real photo (77%) is far outside the band."""
    if not (QR_MIN_SIDE_PT <= rect.width <= QR_MAX_SIDE_PT) or abs(rect.width - rect.height) > rect.width * 0.1:
        return False
    from PIL import Image

    pix = page.get_pixmap(dpi=72, clip=rect)
    gray = Image.open(io.BytesIO(pix.tobytes("png"))).convert("L")
    pixels = list(gray.getdata())
    dark = sum(1 for v in pixels if v < 128) / len(pixels)
    return QR_MIN_DARK_SHARE <= dark <= QR_MAX_DARK_SHARE


def _snap_to_text_lines(
    lines: list[fitz.Rect], x0: float, x1: float, fig_top: float, fig_bottom: float, y0: float, y1: float
) -> tuple[float, float]:
    """Pull each crop edge back to just outside any text line it would cut,
    never into the figure itself."""
    for line in lines:
        if not (line.x1 > x0 and line.x0 < x1):
            continue
        if line.y0 < y0 < line.y1 and line.y1 <= fig_top + 1:
            y0 = min(fig_top - 1, line.y1 + 1)
        if line.y0 < y1 < line.y1 and line.y0 >= fig_bottom - 1:
            y1 = max(fig_bottom + 1, line.y0 - 1)
    return y0, y1


def _owner(box: fitz.Rect, col: int, by_column: dict[int, list[tuple[int, fitz.Rect]]]) -> int | None:
    anchors = by_column[col]
    overlapping = [n for n, a in anchors if box.y0 <= a.y1 and box.y1 >= a.y0]
    if overlapping:
        center = (box.y0 + box.y1) / 2
        return min(overlapping, key=lambda n: abs(dict(anchors)[n].y0 - center))
    above = [n for n, a in anchors if a.y0 <= (box.y0 + box.y1) / 2]
    if above:
        return above[-1]
    if col == 1 and by_column[0]:
        return by_column[0][-1][0]  # continues the left column's last question
    return None  # continues the previous page's last question — not handled


def find_question_figures(pdf_bytes: bytes, questions_by_page: dict[int, set[int]]) -> list[QuestionFigure]:
    """questions_by_page: {page_number: {question numbers starting there}}."""
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    watermark_xrefs = _watermark_xrefs(doc)
    furniture = _furniture_keys(doc)
    results: list[QuestionFigure] = []
    try:
        for page_number, numbers in sorted(questions_by_page.items()):
            if not 1 <= page_number <= doc.page_count:
                continue
            page = doc[page_number - 1]
            mid = page.rect.width / 2
            anchors = _anchor_lines(page, numbers, mid)
            if not anchors:
                continue
            columns = {
                0: (page.rect.x0 + COLUMN_MARGIN_PT, mid - COLUMN_MARGIN_PT),
                1: (mid + COLUMN_MARGIN_PT, page.rect.x1 - COLUMN_MARGIN_PT),
            }
            by_column: dict[int, list[tuple[int, fitz.Rect]]] = {0: [], 1: []}
            for n, rect in anchors.items():
                by_column[0 if rect.x0 < mid else 1].append((n, rect))
            for col in by_column:
                by_column[col].sort(key=lambda t: t[1].y0)
            text_lines = [
                fitz.Rect(line["bbox"])
                for block in page.get_text("dict")["blocks"]
                for line in block.get("lines", [])
                if "".join(s["text"] for s in line["spans"]).strip()
            ]

            parts: dict[int, dict[int, list[fitz.Rect]]] = {}
            for box in _figure_boxes(page, watermark_xrefs, furniture):
                col = 0 if (box.x0 + box.x1) / 2 < mid else 1
                owner = _owner(box, col, by_column)
                if owner is not None:
                    parts.setdefault(owner, {}).setdefault(col, []).append(box)

            for n, by_col in parts.items():
                rects = []
                for col in sorted(by_col):
                    x0, x1 = columns[col]
                    fig_top = min(b.y0 for b in by_col[col])
                    fig_bottom = max(b.y1 for b in by_col[col])
                    y0, y1 = _snap_to_text_lines(
                        text_lines, x0, x1, fig_top, fig_bottom,
                        max(page.rect.y0, fig_top - CROP_PADDING_PT),
                        min(page.rect.y1, fig_bottom + CROP_PADDING_PT),
                    )
                    rects.append((x0, y0, x1, y1))
                results.append(QuestionFigure(n, page_number, tuple(rects)))
    finally:
        doc.close()
    return sorted(results, key=lambda f: f.question_number)


def render_figure(pdf_bytes: bytes, figure: QuestionFigure, dpi: int = 200) -> bytes:
    """PNG of the figure; parts from two columns are stacked vertically."""
    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        page = doc[figure.page_number - 1]
        pixmaps = [page.get_pixmap(dpi=dpi, clip=fitz.Rect(r)) for r in figure.rects]
    if len(pixmaps) == 1:
        return pixmaps[0].tobytes("png")
    from PIL import Image

    images = [Image.open(io.BytesIO(p.tobytes("png"))).convert("RGB") for p in pixmaps]
    sheet = Image.new("RGB", (max(i.width for i in images), sum(i.height for i in images)), "white")
    y = 0
    for image in images:
        sheet.paste(image, (0, y))
        y += image.height
    out = io.BytesIO()
    sheet.save(out, format="PNG")
    return out.getvalue()
