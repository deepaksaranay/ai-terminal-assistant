from __future__ import annotations

from collections import defaultdict
from decimal import Decimal

from .currencies import MINOR_UNITS, quantize
from .errors import MixedCurrencyError
from .store import LedgerStore


def balances_by_currency(store: LedgerStore) -> dict[tuple[str, str], Decimal]:
    """Exact sum of amounts per (account, currency)."""
    totals: dict[tuple[str, str], Decimal] = defaultdict(Decimal)
    for txn in store.all():
        totals[(txn.account, txn.currency)] += txn.amount
    return {
        key: quantize(total, key[1]) if key[1] in MINOR_UNITS else total
        for key, total in totals.items()
    }


def balances(store: LedgerStore) -> dict[str, Decimal]:
    """Sum of amounts per account. Raises MixedCurrencyError if an account mixes currencies."""
    result: dict[str, Decimal] = {}
    currency_of: dict[str, str] = {}
    for (account, currency), total in balances_by_currency(store).items():
        if account in currency_of:
            raise MixedCurrencyError(
                f"account {account!r} holds {currency_of[account]} and {currency}; "
                "use balances_by_currency()"
            )
        currency_of[account] = currency
        result[account] = total
    return result
