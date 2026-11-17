from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class Transaction:
    """A single ledger entry. Negative amounts are money leaving the account.

    ``amount`` is always a ``Decimal``. For backwards compatibility, ``int``,
    ``float`` and ``str`` values are coerced on construction; floats go via
    ``str()`` so ``0.1`` becomes ``Decimal('0.1')``, not its binary expansion.
    """

    account: str
    date: date
    amount: Decimal
    currency: str
    description: str
    external_id: str | None = None

    def __post_init__(self) -> None:
        value = self.amount
        if isinstance(value, bool) or not isinstance(value, (Decimal, int, float, str)):
            raise TypeError(f"amount must be Decimal, int, float or str, not {type(value).__name__}")
        if not isinstance(value, Decimal):
            value = Decimal(str(value))
        if not value.is_finite():
            raise ValueError("amount must be finite")
        object.__setattr__(self, "amount", value)
