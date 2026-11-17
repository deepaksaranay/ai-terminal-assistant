from __future__ import annotations

from collections import defaultdict

from .store import LedgerStore


def balances(store: LedgerStore) -> dict[str, float]:
    """Sum of amounts per account."""
    totals: dict[str, float] = defaultdict(float)
    for txn in store.all():
        totals[txn.account] += txn.amount
    return dict(totals)
