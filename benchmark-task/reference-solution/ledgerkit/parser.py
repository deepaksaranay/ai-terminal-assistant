from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Iterator

from .currencies import MINOR_UNITS, quantize
from .errors import ErrorCode, ImportFileError, RowError
from .models import Transaction

REQUIRED_COLUMNS = ("account", "date", "amount", "currency", "description")
_NON_EMPTY = ("account", "date", "amount", "currency")

_NUMBER = r"(?P<int>\d{1,3}(?:,\d{3})+|\d+)(?:\.(?P<frac>\d+))?"
_SIGNED_RE = re.compile(rf"^(?P<sign>[+-])?{_NUMBER}$")
_PAREN_RE = re.compile(rf"^\({_NUMBER}\)$")
_DATE_RE = re.compile(r"^(\d{4})([-/])(\d{2})\2(\d{2})$")


class FieldError(ValueError):
    def __init__(self, code: ErrorCode, field: str | None, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.field = field
        self.message = message


@dataclass(frozen=True)
class RawRecord:
    line: int
    values: dict[str, str] | None  # None => malformed (column count mismatch)
    width: int


# --------------------------------------------------------------------------- #
# field parsers
# --------------------------------------------------------------------------- #
def parse_date(text: str) -> date:
    m = _DATE_RE.match(text.strip())
    if not m:
        raise FieldError(ErrorCode.INVALID_DATE, "date", f"invalid date {text!r}")
    try:
        return date(int(m.group(1)), int(m.group(3)), int(m.group(4)))
    except ValueError:
        raise FieldError(ErrorCode.INVALID_DATE, "date", f"impossible date {text!r}") from None


def parse_currency(text: str) -> str:
    code = text.strip().upper()
    if code not in MINOR_UNITS:
        raise FieldError(ErrorCode.UNKNOWN_CURRENCY, "currency", f"unknown currency {text!r}")
    return code


def parse_amount(text: str, currency: str) -> Decimal:
    raw = text.strip()
    negative = False
    m = _PAREN_RE.match(raw)
    if m:
        negative = True
    else:
        m = _SIGNED_RE.match(raw)
        if not m:
            raise FieldError(ErrorCode.INVALID_AMOUNT, "amount", f"invalid amount {text!r}")
        negative = m.group("sign") == "-"
    frac = m.group("frac") or ""
    if len(frac) > MINOR_UNITS[currency]:
        raise FieldError(
            ErrorCode.PRECISION_EXCEEDED,
            "amount",
            f"{text.strip()!r} has more than {MINOR_UNITS[currency]} decimal place(s) for {currency}",
        )
    value = Decimal(m.group("int").replace(",", "") + ("." + frac if frac else ""))
    if negative:
        value = -value
    return quantize(value, currency)


def parse_values(values: dict[str, str]) -> Transaction:
    """Validate one record's values, raising FieldError on the first problem."""
    for name in _NON_EMPTY:
        if not values.get(name, "").strip():
            raise FieldError(ErrorCode.MISSING_FIELD, name, f"{name} is required")
    when = parse_date(values["date"])
    currency = parse_currency(values["currency"])
    amount = parse_amount(values["amount"], currency)
    ext = values.get("id", "").strip() or None
    return Transaction(
        account=values["account"].strip(),
        date=when,
        amount=amount,
        currency=currency,
        description=values.get("description", "").strip(),
        external_id=ext,
    )


# --------------------------------------------------------------------------- #
# file reading
# --------------------------------------------------------------------------- #
def read_records(path: str | Path) -> Iterator[RawRecord]:
    """Yield records with the physical line number on which each one starts.

    Raises ImportFileError if the header is absent or lacks required columns.
    """
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.reader(fh)
        try:
            header = next(reader)
        except StopIteration:
            raise ImportFileError("file is empty") from None
        names = [h.strip().lower() for h in header]
        missing = [c for c in REQUIRED_COLUMNS if c not in names]
        if missing:
            raise ImportFileError(f"header is missing required column(s): {', '.join(missing)}")
        index: dict[str, int] = {}
        for i, name in enumerate(names):
            index.setdefault(name, i)

        prev_line = reader.line_num
        for row in reader:
            start = prev_line + 1
            prev_line = reader.line_num
            if not row:  # blank line
                continue
            if len(row) != len(header):
                yield RawRecord(start, None, len(row))
                continue
            yield RawRecord(start, {name: row[i] for name, i in index.items()}, len(row))


# --------------------------------------------------------------------------- #
# backwards-compatible helpers (kept from 0.3.0)
# --------------------------------------------------------------------------- #
def read_rows(path: str | Path) -> Iterator[dict[str, str]]:
    """Yield each well-formed data row as a dict keyed by (normalized) header."""
    for rec in read_records(path):
        if rec.values is not None:
            yield rec.values


def parse_row(row: dict[str, str]) -> Transaction | None:
    """Convert one row dict into a Transaction, or None if it is invalid."""
    try:
        return parse_values({k.strip().lower(): v for k, v in row.items() if k is not None})
    except (FieldError, AttributeError):
        return None


def to_row_error(line: int, exc: FieldError) -> RowError:
    return RowError(line=line, code=exc.code, field=exc.field, message=exc.message)


__all__ = [
    "REQUIRED_COLUMNS",
    "FieldError",
    "RawRecord",
    "parse_amount",
    "parse_currency",
    "parse_date",
    "parse_row",
    "parse_values",
    "read_records",
    "read_rows",
    "to_row_error",
]
