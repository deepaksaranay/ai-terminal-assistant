from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from .models import Transaction


class LedgerStore:
    """Holds transactions in memory and persists them to a JSON file."""

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path is not None else None
        self._transactions: list[Transaction] = []
        if self.path is not None and self.path.exists():
            self._load()

    def add(self, txn: Transaction) -> None:
        self._transactions.append(txn)

    def all(self) -> list[Transaction]:
        return list(self._transactions)

    def __len__(self) -> int:
        return len(self._transactions)

    def save(self) -> None:
        if self.path is None:
            return
        data = [
            {
                "account": t.account,
                "date": t.date.isoformat(),
                "amount": t.amount,
                "currency": t.currency,
                "description": t.description,
                "external_id": t.external_id,
            }
            for t in self._transactions
        ]
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)

    def _load(self) -> None:
        with open(self.path, encoding="utf-8") as fh:
            data = json.load(fh)
        for item in data:
            self._transactions.append(
                Transaction(
                    account=item["account"],
                    date=date.fromisoformat(item["date"]),
                    amount=item["amount"],
                    currency=item["currency"],
                    description=item["description"],
                    external_id=item.get("external_id"),
                )
            )
