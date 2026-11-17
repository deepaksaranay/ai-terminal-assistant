from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from .errors import ErrorCode, ImportValidationError, RowError
from .models import Transaction
from .parser import FieldError, parse_values, read_records, to_row_error
from .store import LedgerStore

Fingerprint = tuple[object, ...]


@dataclass
class ImportReport:
    imported: int = 0
    duplicates: int = 0
    errors: list[RowError] = field(default_factory=list)

    @property
    def rejected(self) -> int:
        return len(self.errors)

    @property
    def skipped(self) -> int:
        """Deprecated alias for ``rejected`` (kept for 0.3.x callers)."""
        return self.rejected


def normalize_description(text: str) -> str:
    return " ".join(text.split()).casefold()


def fingerprint(txn: Transaction) -> Fingerprint:
    return (txn.account, txn.date, txn.amount, txn.currency, normalize_description(txn.description))


def import_file(path: str | Path, store: LedgerStore, *, strict: bool = False) -> ImportReport:
    """Import a CSV statement into ``store``.

    Validation happens entirely before the store is touched, so strict-mode
    aborts and file-level errors leave it unchanged. If saving fails the
    in-memory store is rolled back and the exception re-raised.
    """
    errors: list[RowError] = []
    seen_ids: set[tuple[str, str]] = set()
    with_id: list[Transaction] = []
    # fingerprint -> transactions (in file order) for rows without an id
    without_id: dict[Fingerprint, list[Transaction]] = defaultdict(list)
    order: list[Transaction] = []  # valid rows in file order

    for rec in read_records(path):
        if rec.values is None:
            errors.append(
                RowError(rec.line, ErrorCode.MALFORMED_ROW, None,
                         f"row has {rec.width} field(s), header has a different count")
            )
            continue
        try:
            txn = parse_values(rec.values)
        except FieldError as exc:
            errors.append(to_row_error(rec.line, exc))
            continue
        if txn.external_id is not None:
            key = (txn.account, txn.external_id)
            if key in seen_ids:
                errors.append(
                    RowError(rec.line, ErrorCode.DUPLICATE_ID_IN_FILE, "id",
                             f"id {txn.external_id!r} already appeared earlier in this file")
                )
                continue
            seen_ids.add(key)
            with_id.append(txn)
        else:
            without_id[fingerprint(txn)].append(txn)
        order.append(txn)

    errors.sort(key=lambda e: e.line)
    if strict and errors:
        raise ImportValidationError(errors)

    existing = store.all()
    stored_ids = {(t.account, t.external_id) for t in existing if t.external_id is not None}
    stored_prints = Counter(fingerprint(t) for t in existing if t.external_id is None)

    report = ImportReport(errors=errors)
    to_add: set[int] = set()  # id() of transactions selected for insertion

    for txn in with_id:
        if (txn.account, txn.external_id) in stored_ids:
            report.duplicates += 1
        else:
            to_add.add(id(txn))

    for fp, txns in without_id.items():
        n, m = len(txns), stored_prints.get(fp, 0)
        report.duplicates += min(n, m)
        # add the *last* n - m occurrences in file order
        for txn in txns[m:] if m < n else []:
            to_add.add(id(txn))

    new = [txn for txn in order if id(txn) in to_add]
    report.imported = len(new)

    store.extend(new)
    try:
        store.save()
    except BaseException:
        store.replace_all(existing)
        raise
    return report
