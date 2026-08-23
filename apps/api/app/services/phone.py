import re

# India-only for now, matching this product's scope (NEET is India-specific).
# A bare 10-digit mobile number is assumed to be +91; anything already
# carrying a country code must be exactly 91 + 10 digits.
_INDIAN_MOBILE = re.compile(r"^91\d{10}$")


def normalize_phone(raw: str) -> str:
    """Normalizes to E.164 (+91XXXXXXXXXX). Raises ValueError on anything
    that isn't a plausible Indian mobile number, so callers can turn that
    into a clean 400 without re-deriving the validation logic."""
    digits = re.sub(r"\D", "", raw)
    if len(digits) == 10:
        digits = "91" + digits
    if not _INDIAN_MOBILE.fullmatch(digits):
        raise ValueError("invalid_phone")
    return "+" + digits
