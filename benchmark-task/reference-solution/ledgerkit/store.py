from __future__ import annotations

import json
import os
import tempfile
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from .currencies import MINOR_UNITS, quantize
from .models import Transaction

FORMAT_VERSION = 2


class LedgerStore:
    """Holds transactions in memory and persists them to a JSON file."""

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path is not None else None
        self._transactions: list[Transaction] = []
        if self.path is not None and self.path.exists():
            self._load()

    # -- mutation ---------------------------------------------------------- #
    def add(self, txn: Transaction) -> None:
        self._transactions.append(txn)

    def extend(self, txns: list[Transaction]) -> None:
        self._transactions.extend(txns)

    def replace_all(self, txns: list[Transaction]) -> None:
        """Replace the in-memory contents (used for rollback)."""
        self._transactions = list(txns)

    # -- access ------------------------------------------------------------ #
    def all(self) -> list[Transaction]:
        return list(self._transactions)

    def __len__(self) -> int:
        return len(self._transactions)

    # -- persistence ------------------------------------------------------- #
    def save(self) -> None:
        if self.path is None:
            return
        payload = {
            "version": FORMAT_VERSION,
            "transactions": [_encode(t) for t in self._transactions],
        }
        text = json.dumps(payload, indent=2)
        directory = self.path.parent if str(self.path.parent) else Path(".")
        fd, tmp_name = tempfile.mkstemp(
            dir=directory, prefix=f".{self.path.name}.", suffix=".tmp"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(text)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp_name, self.path)
        except BaseException:
            try:
                os.unlink(tmp_name)
            except FileNotFoundError:
                pass
            raise

    def _load(self) -> None:
        with open(self.path, encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, list):  # legacy (version 1): bare list, float amounts
            items, legacy = data, True
        elif isinstance(data, dict):
            version = data.get("version")
            if not isinstance(version, int) or version > FORMAT_VERSION or version < 2:
                raise ValueError(f"unsupported ledger format version: {version!r}")
            items, legacy = data.get("transactions", []), False
        else:
            raise ValueError("unrecognized ledger file format")
        self._transactions = [_decode(item, legacy) for item in items]


def _encode(t: Transaction) -> dict[str, Any]:
    return {
        "account": t.account,
        "date": t.date.isoformat(),
        "amount": str(t.amount),
        "currency": t.currency,
        "description": t.description,
        "external_id": t.external_id,
    }


def _decode(item: dict[str, Any], legacy: bool) -> Transaction:
    currency = item["currency"]
    raw = item["amount"]
    amount = Decimal(str(raw)) if legacy or not isinstance(raw, str) else Decimal(raw)
    if currency in MINOR_UNITS:
        amount = quantize(amount, currency)
    return Transaction(
        account=item["account"],
        date=date.fromisoformat(item["date"]),
        amount=amount,
        currency=currency,
        description=item["description"],
        external_id=item.get("external_id"),
    )
