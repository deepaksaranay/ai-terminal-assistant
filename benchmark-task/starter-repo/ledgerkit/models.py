from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Transaction:
    """A single ledger entry. Negative amounts are money leaving the account."""

    account: str
    date: date
    amount: float
    currency: str
    description: str
    external_id: str | None = None
