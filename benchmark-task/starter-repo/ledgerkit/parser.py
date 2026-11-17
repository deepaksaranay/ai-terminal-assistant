from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path
from typing import Iterator

from .models import Transaction

REQUIRED_COLUMNS = ("account", "date", "amount", "currency", "description")


def read_rows(path: str | Path) -> Iterator[dict[str, str]]:
    """Yield each data row of the CSV file as a dict keyed by header name."""
    with open(path, newline="", encoding="utf-8") as fh:
        yield from csv.DictReader(fh)


def parse_row(row: dict[str, str]) -> Transaction | None:
    """Convert one CSV row into a Transaction, or None if it cannot be parsed."""
    try:
        when = datetime.strptime(row["date"].strip(), "%Y-%m-%d").date()
        amount = float(row["amount"])
    except (KeyError, ValueError, AttributeError):
        return None
    return Transaction(
        account=row["account"].strip(),
        date=when,
        amount=amount,
        currency=row["currency"].strip().upper(),
        description=row["description"].strip(),
        external_id=(row.get("id") or None),
    )
