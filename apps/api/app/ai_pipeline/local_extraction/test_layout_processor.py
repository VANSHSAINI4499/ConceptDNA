"""Coverage for layout_processor.py's pure geometry/merge logic —
detect_layout itself needs the real PP-DocLayout model (see
test_layout_processor_integration.py); everything here is deterministic and
fast."""

from app.ai_pipeline.local_extraction.ir import TextBlock
from app.ai_pipeline.local_extraction.layout_processor import (
    LayoutRegion,
    _overlap_fraction,
    assign_blocks_to_regions,
    compute_reading_order,
)


def _text_block(id_, bbox, reading_order=0, confidence=0.9, text="x") -> TextBlock:
    return TextBlock(id=id_, page=1, bbox=bbox, type="text", reading_order=reading_order, confidence=confidence, text=text)


def test_overlap_fraction_full_containment_is_one():
    a = (10, 10, 20, 20)
    b = (0, 0, 100, 100)
    assert _overlap_fraction(a, b) == 1.0


def test_overlap_fraction_no_overlap_is_zero():
    assert _overlap_fraction((0, 0, 10, 10), (20, 20, 30, 30)) == 0.0


def test_overlap_fraction_partial():
    a = (0, 0, 10, 10)  # area 100
    b = (5, 5, 15, 15)  # intersection is (5,5,10,10) = area 25
    assert _overlap_fraction(a, b) == 0.25


def test_compute_reading_order_detects_two_column_layout():
    # Left column: two regions stacked; right column: two regions stacked.
    # A naive top-to-bottom sort would interleave them by absolute y;
    # column-aware order must keep the whole left column before the right.
    regions = [
        LayoutRegion("text", (0, 0, 90, 50), 0.9),      # left, top
        LayoutRegion("text", (110, 0, 200, 40), 0.9),   # right, top (shorter, so its top could tie/beat left's second block)
        LayoutRegion("text", (0, 60, 90, 110), 0.9),    # left, bottom
        LayoutRegion("text", (110, 50, 200, 100), 0.9), # right, bottom
    ]
    order = compute_reading_order(regions, page_width=200)
    # left-top, left-bottom must both precede right-top, right-bottom
    left_positions = [order[0], order[2]]
    right_positions = [order[1], order[3]]
    assert max(left_positions) < min(right_positions)


def test_compute_reading_order_falls_back_to_top_to_bottom_for_single_column():
    regions = [
        LayoutRegion("title", (0, 0, 200, 20), 0.9),
        LayoutRegion("text", (0, 30, 200, 80), 0.9),
        LayoutRegion("text", (0, 90, 200, 140), 0.9),
    ]
    order = compute_reading_order(regions, page_width=200)
    assert order == [0, 1, 2]


def test_assign_blocks_to_regions_relabels_type_from_overlapping_region():
    block = _text_block("b1", (10, 10, 20, 20), text="(2) Kelvin")
    region = LayoutRegion("option", (0, 0, 100, 100), 0.95)
    merged = assign_blocks_to_regions([block], [region])
    assert merged[0].type == "option"


def test_assign_blocks_to_regions_keeps_original_type_when_no_overlap():
    block = _text_block("b1", (500, 500, 510, 510), text="stray")
    region = LayoutRegion("table", (0, 0, 100, 100), 0.95)
    merged = assign_blocks_to_regions([block], [region])
    assert merged[0].type == "text"


def test_assign_blocks_to_regions_returns_input_unchanged_when_no_regions():
    block = _text_block("b1", (0, 0, 10, 10))
    merged = assign_blocks_to_regions([block], [])
    assert merged == [block]
