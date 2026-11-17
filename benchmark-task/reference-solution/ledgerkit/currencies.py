"""ISO-4217 currencies supported by ledgerkit and their minor units."""

from __future__ import annotations

from decimal import Decimal

MINOR_UNITS: dict[str, int] = {
    "USD": 2,
    "EUR": 2,
    "GBP": 2,
    "INR": 2,
    "CAD": 2,
    "AUD": 2,
    "CHF": 2,
    "JPY": 0,
    "KRW": 0,
    "KWD": 3,
    "BHD": 3,
}


def quantum(currency: str) -> Decimal:
    """Smallest representable step for ``currency`` (e.g. Decimal('0.01'))."""
    return Decimal(1).scaleb(-MINOR_UNITS[currency])


def quantize(amount: Decimal, currency: str) -> Decimal:
    """Round-free quantization to minor units; normalizes negative zero."""
    value = amount.quantize(quantum(currency))
    if value.is_zero():
        value = abs(value)
    return value
