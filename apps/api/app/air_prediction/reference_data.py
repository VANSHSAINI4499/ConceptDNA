"""AIR Prediction's cold-start reference data — the ONLY place these
approximate anchors live. See app/air_prediction/service.py's module
docstring for the full explanation of why this exists and what it is
not. When a verified historical NEET marks-to-rank dataset is sourced,
replace the contents of this file only — service.py, schemas.py,
router.py, the API contract, and the frontend all stay unchanged.

NOT AN OFFICIAL OR IMPORTED DATASET. These are rough, order-of-magnitude
anchor points reflecting the general, widely-known shape of NEET's
score distribution (heavily top-skewed — small mark differences near
the top swing rank by tens of thousands), not figures pulled from any
specific year's official NTA percentile table. Never present these
numbers, or anything derived from them, as precise or authoritative.
"""

# (marks_out_of_720, approximate_percentile) anchor points, ascending.
# predict_air() linearly interpolates between the nearest two anchors —
# this is intentionally coarse, not a fitted curve.
MARKS_PERCENTILE_ANCHORS: list[tuple[float, float]] = [
    (0, 0.0),
    (50, 0.8),
    (100, 3.0),
    (150, 9.0),
    (200, 19.0),
    (250, 32.0),
    (300, 47.0),
    (350, 63.0),
    (400, 77.0),
    (440, 85.0),
    (480, 91.0),
    (520, 95.0),
    (560, 97.5),
    (600, 99.0),
    (650, 99.8),
    (720, 99.99),
]

# Order-of-magnitude NEET applicant pool, used only to turn a percentile
# into an approximate rank count. Actual figure varies year to year
# (roughly 1.8-2.4 million in recent years per public reporting) — not
# claimed as any specific year's exact registered-candidate count.
APPROXIMATE_CANDIDATE_POOL = 2_200_000
