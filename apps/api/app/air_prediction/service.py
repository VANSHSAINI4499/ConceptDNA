"""AIR Prediction (Phase 6, Phases.md): a provisional, always-ranged
rank estimate — never a bare number (PRD.md's explicit non-negotiable).

Cold-start problem: the spec calls for seeding this on "public
historical NEET marks-to-rank data" (Phases.md, PRD.md), but a
repo-wide search before writing this module confirmed no such dataset
exists anywhere in this codebase — not a CSV, not a seed script,
nothing. There is no way for this service to fetch one at runtime
either. Per explicit user direction: use approximate, well-known
general NEET score-distribution trends (app/air_prediction/
reference_data.py) as a provisional model ONLY.

This is NEVER an official or exact AIR. It is not calibrated on any
specific year's verified NTA percentile table. It exists to give a
Student a directionally honest, appropriately wide estimate today,
with the model isolated (reference_data.py is the sole data source)
so a verified historical dataset can be swapped in later without
touching this function's signature, the router, the schema, or the
frontend.
"""

import uuid

from sqlalchemy.orm import Session

from app.air_prediction.reference_data import APPROXIMATE_CANDIDATE_POOL, MARKS_PERCENTILE_ANCHORS
from app.air_prediction.schemas import AirPredictionResponse
from app.analytics.service import compute_student_analytics

NEET_FULL_MARKS = 720.0

METHODOLOGY_NOTE = (
    "Provisional estimate, not an official AIR. Calibrated on general, publicly-known "
    "NEET score-distribution trends — not a verified historical dataset or official NTA "
    "data. The range narrows only as you complete more tests."
)


def _interpolate_percentile(marks: float) -> float:
    marks = max(0.0, min(NEET_FULL_MARKS, marks))
    anchors = MARKS_PERCENTILE_ANCHORS
    for (m0, p0), (m1, p1) in zip(anchors, anchors[1:]):
        if m0 <= marks <= m1:
            if m1 == m0:
                return p0
            frac = (marks - m0) / (m1 - m0)
            return p0 + frac * (p1 - p0)
    return anchors[-1][1]


def predict_air(db: Session, student_id: uuid.UUID) -> AirPredictionResponse:
    analytics = compute_student_analytics(db, student_id)

    # A Milestone test (phases_of_question.md Phase 4) is the same
    # 180-question, all-4-subject, full-length format as Mock — it belongs
    # in the same "most representative of a real NEET sitting" bucket, not
    # lumped in with partial-length Diagnostic/Practice attempts.
    full_length_attempts = [p for p in analytics.progression if p.test_type in ("mock", "milestone")]
    other_attempts = [p for p in analytics.progression if p.test_type not in ("mock", "milestone")]

    if full_length_attempts:
        source, basis, basis_label = full_length_attempts, "mock", "mock/milestone test(s)"
    elif other_attempts:
        source, basis, basis_label = other_attempts, "other", "diagnostic/practice test(s)"
    else:
        return AirPredictionResponse(has_data=False)

    # Scale each attempt's score to a full-720 NEET-equivalent mark
    # before averaging — diagnostic/practice attempts aren't necessarily
    # full-length, so raw scores aren't directly comparable to a real
    # NEET mark without this.
    scaled = [
        (p.score / p.max_possible_score) * NEET_FULL_MARKS
        for p in source
        if p.max_possible_score
    ]
    if not scaled:
        return AirPredictionResponse(has_data=False)

    predicted_marks = sum(scaled) / len(scaled)
    percentile = _interpolate_percentile(predicted_marks)
    point_rank = max(1, round(APPROXIMATE_CANDIDATE_POOL * (1 - percentile / 100)))

    # Range width narrows only as real data justifies it — mock attempts
    # are the most representative of an actual NEET sitting, so they
    # narrow the range faster than diagnostic/practice data does. Floors
    # keep this from ever collapsing to false precision, per explicit
    # instruction to keep ranges conservative.
    n = len(scaled)
    width_fraction = max(0.10, 0.45 - 0.05 * n) if basis == "mock" else max(0.25, 0.60 - 0.05 * n)

    rank_low = max(1, round(point_rank * (1 - width_fraction)))
    rank_high = min(APPROXIMATE_CANDIDATE_POOL, round(point_rank * (1 + width_fraction)))
    # predicted_marks can legitimately be negative (NEET's own -1 wrong-answer
    # penalty makes a low-accuracy student's raw average genuinely negative)
    # — clamp BOTH ends to the real NEET marks range [0, 720], not just one,
    # so a negative predicted_marks can't produce a negative "high" bound
    # once widened outward.
    marks_low = max(0, min(int(NEET_FULL_MARKS), round(predicted_marks * (1 - width_fraction / 2))))
    marks_high = max(0, min(int(NEET_FULL_MARKS), round(predicted_marks * (1 + width_fraction / 2))))
    if marks_high < marks_low:
        marks_low, marks_high = marks_high, marks_low

    return AirPredictionResponse(
        has_data=True,
        predicted_marks_low=marks_low,
        predicted_marks_high=marks_high,
        predicted_rank_low=rank_low,
        predicted_rank_high=rank_high,
        percentile_estimate=round(percentile, 1),
        confidence_basis=f"Based on {n} {basis_label}",
        methodology_note=METHODOLOGY_NOTE,
    )
