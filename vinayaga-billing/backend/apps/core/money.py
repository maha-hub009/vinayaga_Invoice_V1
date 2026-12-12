"""Decimal-safe money helpers. All financial maths goes through here."""
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

TWO_PLACES = Decimal("0.01")


def D(value) -> Decimal:
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError(f"Invalid decimal value: {value!r}") from exc


def money(value) -> Decimal:
    """Round to 2 decimal places, half-up (consistent everywhere)."""
    return D(value).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
