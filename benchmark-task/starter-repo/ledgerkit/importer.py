from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .parser import parse_row, read_rows
from .store import LedgerStore


@dataclass
class ImportReport:
    imported: int = 0
    skipped: int = 0


def import_file(path: str | Path, store: LedgerStore) -> ImportReport:
    """Import every parseable row of a CSV file into the store and save it."""
    report = ImportReport()
    for row in read_rows(path):
        txn = parse_row(row)
        if txn is None:
            report.skipped += 1
            continue
        store.add(txn)
        report.imported += 1
    store.save()
    return report
