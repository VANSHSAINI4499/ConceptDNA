"""Real Gemini API pricing, per 1M tokens (standard/pay-as-you-go tier, not
free-tier — free tier is $0 up to its RPD caps, but this pipeline routinely
exhausts free tier, so cost tracking assumes the paid rate would apply once
billing is enabled). Sourced from ai.google.dev/gemini-api/docs/pricing,
checked 2026-08-04. Prices are per-model, input/output, in USD per 1,000,000
tokens. Image inputs are billed as tokens (see the tiling formula this
pipeline's cost report derives from) — there is no separate "per image" fee
on top of the token cost.

Two models used in this pipeline's fallback chains (gemini-flash-latest,
gemini-flash-lite-latest) are rolling aliases not listed with their own
price on the public pricing page — priced here as their most likely current
target (gemini-2.5-flash / gemini-2.5-flash-lite respectively) and flagged
as an assumption, not a confirmed price.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class ModelPrice:
    input_per_1m: float
    output_per_1m: float
    is_alias_assumption: bool = False


GEMINI_PRICING: dict[str, ModelPrice] = {
    "gemini-2.5-pro": ModelPrice(1.25, 10.00),
    "gemini-3.6-flash": ModelPrice(1.50, 7.50),
    "gemini-3.5-flash": ModelPrice(1.50, 9.00),
    "gemini-2.5-flash": ModelPrice(0.30, 2.50),
    "gemini-2.0-flash": ModelPrice(0.10, 0.40),
    "gemini-2.0-flash-001": ModelPrice(0.10, 0.40),
    "gemini-flash-latest": ModelPrice(0.30, 2.50, is_alias_assumption=True),
    "gemini-3.5-flash-lite": ModelPrice(0.30, 2.50),
    "gemini-3.1-flash-lite": ModelPrice(0.25, 1.50),
    "gemini-2.5-flash-lite": ModelPrice(0.10, 0.40),
    "gemini-2.0-flash-lite": ModelPrice(0.075, 0.30),
    "gemini-2.0-flash-lite-001": ModelPrice(0.075, 0.30),
    "gemini-flash-lite-latest": ModelPrice(0.10, 0.40, is_alias_assumption=True),
    "gemini-3-flash-preview": ModelPrice(0.50, 3.00),
}


def estimate_cost_usd(model: str, input_tokens: int, output_tokens: int) -> float | None:
    """Returns None (rather than guessing) for a model not in the pricing
    table, so a genuinely unknown model shows up as a visible gap in a cost
    report instead of a silently wrong number."""
    price = GEMINI_PRICING.get(model)
    if price is None:
        return None
    return (input_tokens / 1_000_000) * price.input_per_1m + (output_tokens / 1_000_000) * price.output_per_1m
