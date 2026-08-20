from pydantic import BaseModel


class AirPredictionResponse(BaseModel):
    has_data: bool

    # Deliberately no singular "predicted_rank" or "predicted_marks"
    # field anywhere in this schema — only ranges. PRD.md: "AIR
    # Prediction always shows a confidence range, never a bare single
    # number." A frontend bug literally cannot render a bare rank if
    # there's no bare-rank field to read from.
    predicted_marks_low: int | None = None
    predicted_marks_high: int | None = None
    predicted_rank_low: int | None = None
    predicted_rank_high: int | None = None
    percentile_estimate: float | None = None

    # Server-composed so these can't drift from the disclaimer's actual
    # wording independently of the frontend that renders them.
    confidence_basis: str | None = None
    methodology_note: str | None = None
