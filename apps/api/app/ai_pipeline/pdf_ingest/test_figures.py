"""Synthetic two-column pages recreating each real case figures.py handles."""

import io
import random

import fitz
from PIL import Image

from app.ai_pipeline.pdf_ingest.figures import find_question_figures, render_figure

W, H = 595, 842


def _png(width: int, height: int, *, dark_share: float, seed: int = 0) -> bytes:
    rng = random.Random(seed)
    img = Image.new("L", (width, height))
    img.putdata([0 if rng.random() < dark_share else 255 for _ in range(width * height)])
    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()


def _draw_circuit(page: fitz.Page, x: float, y: float) -> None:
    """A labelled box-and-wires figure: plenty of segments, one label."""
    page.draw_rect(fitz.Rect(x, y, x + 100, y + 60))
    for i in range(6):
        page.draw_line(fitz.Point(x + 10 + i * 12, y + 20), fitz.Point(x + 16 + i * 12, y + 40))
    page.insert_text(fitz.Point(x + 40, y + 75), "R")


def _doc(build) -> bytes:
    doc = fitz.open()
    for _ in range(3):  # three pages so repeated drawings count as furniture
        doc.new_page(width=W, height=H)
    build(doc)
    return doc.tobytes()


def _figures(pdf: bytes, numbers_by_page: dict[int, set[int]]) -> dict[int, tuple]:
    return {f.question_number: f.rects for f in find_question_figures(pdf, numbers_by_page)}


def test_drawn_figure_belongs_to_its_question_and_fraction_bar_is_ignored():
    def build(doc):
        p = doc[0]
        p.insert_text(fitz.Point(28, 60), "1. A circuit is shown below.")
        _draw_circuit(p, 60, 80)
        p.insert_text(fitz.Point(40, 170), "(1) 2 ohm")
        p.insert_text(fitz.Point(28, 300), "2. Find x when x equals one half.")
        p.draw_line(fitz.Point(120, 320), fitz.Point(150, 320))  # a fraction bar
        p.insert_text(fitz.Point(40, 340), "(1) 1")

    figs = _figures(_doc(build), {1: {1, 2}})
    assert set(figs) == {1}
    (x0, y0, x1, y1), = figs[1]
    assert y0 < 80 and y1 > 140  # covers the drawing
    assert x1 <= W / 2  # stays in its column


def test_figure_drawn_around_its_number_is_not_given_to_the_previous_question():
    # Real case Q71: the reaction scheme starts ABOVE "71." and runs past it.
    def build(doc):
        p = doc[0]
        p.insert_text(fitz.Point(28, 400), "70. Statement I and Statement II are given.")
        p.insert_text(fitz.Point(40, 420), "(1) Both correct")
        _draw_circuit(p, 70, 545)  # spans y 545-620; centre is above "71."
        p.insert_text(fitz.Point(28, 590), "71.")  # number printed beside the scheme
        p.insert_text(fitz.Point(40, 640), "In the above reaction, P is")

    figs = _figures(_doc(build), {1: {70, 71}})
    assert set(figs) == {71}


def test_drawing_repeated_on_every_page_is_furniture_not_a_figure():
    def build(doc):
        for page in doc:  # a vector watermark in the middle of every page
            page.draw_circle(fitz.Point(150, 300), 40)
            for i in range(8):
                page.draw_line(fitz.Point(120 + i * 6, 280), fitz.Point(124 + i * 6, 320))
        doc[0].insert_text(fitz.Point(28, 60), "1. What is the SI unit of force?")
        doc[0].insert_text(fitz.Point(40, 80), "(1) newton")

    assert _figures(_doc(build), {1: {1}}) == {}


def test_qr_code_is_not_a_figure_but_a_raster_diagram_is():
    def build(doc):
        p = doc[0]
        p.insert_text(fitz.Point(28, 60), "1. The graph shown below")
        p.insert_image(fitz.Rect(60, 80, 200, 160), stream=_png(140, 80, dark_share=0.05, seed=1))
        p.insert_text(fitz.Point(28, 700), "2. Last question of the paper")
        p.insert_image(fitz.Rect(60, 720, 110, 770), stream=_png(50, 50, dark_share=0.47, seed=2))  # QR-like

    figs = _figures(_doc(build), {1: {1, 2}})
    assert set(figs) == {1}


def test_figure_made_of_small_image_tiles_is_found():
    # Real case: a capacitor diagram drawn as ~200 raster tiles of 6x6pt.
    def build(doc):
        p = doc[0]
        p.insert_text(fitz.Point(28, 60), "1. Capacitors are connected as shown in figure")
        tile = _png(6, 6, dark_share=0.1, seed=3)
        for row in range(5):
            for col in range(12):
                p.insert_image(fitz.Rect(60 + col * 6, 80 + row * 6, 66 + col * 6, 86 + row * 6), stream=tile)

    assert set(_figures(_doc(build), {1: {1}})) == {1}


def test_inline_equation_image_on_a_text_line_is_not_a_figure():
    # Real case: "|A x B| = (A.B)/sqrt3" rendered as one image inside a line.
    def build(doc):
        p = doc[0]
        p.insert_text(fitz.Point(28, 60), "1. If")
        p.insert_image(fitz.Rect(48, 48, 108, 78), stream=_png(60, 30, dark_share=0.08, seed=4))
        p.insert_text(fitz.Point(112, 60), "then the angle is")

    assert _figures(_doc(build), {1: {1}}) == {}


def test_question_with_no_drawing_gets_no_figure():
    def build(doc):
        doc[0].insert_text(fitz.Point(28, 60), "1. Plain text question")
        doc[0].insert_text(fitz.Point(40, 80), "(1) a")

    assert _figures(_doc(build), {1: {1}}) == {}


def test_render_produces_a_png():
    def build(doc):
        doc[0].insert_text(fitz.Point(28, 60), "1. A circuit is shown below.")
        _draw_circuit(doc[0], 60, 80)

    pdf = _doc(build)
    (figure,) = find_question_figures(pdf, {1: {1}})
    assert render_figure(pdf, figure).startswith(b"\x89PNG")
