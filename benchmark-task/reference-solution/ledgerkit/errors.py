from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class ErrorCode(str, Enum):
    MALFORMED_ROW = "MALFORMED_ROW"
    MISSING_FIELD = "MISSING_FIELD"
    INVALID_DATE = "INVALID_DATE"
    UNKNOWN_CURRENCY = "UNKNOWN_CURRENCY"
    INVALID_AMOUNT = "INVALID_AMOUNT"
    PRECISION_EXCEEDED = "PRECISION_EXCEEDED"
    DUPLICATE_ID_IN_FILE = "DUPLICATE_ID_IN_FILE"


@dataclass(frozen=True)
class RowError:
    line: int
    code: ErrorCode
    field: str | None
    message: str


class ImportFileError(Exception):
    """The file as a whole cannot be imported (missing/empty header)."""


class ImportValidationError(Exception):
    """Raised in strict mode when any row is invalid."""

    def __init__(self, errors: list[RowError]) -> None:
        self.errors = sorted(errors, key=lambda e: e.line)
        super().__init__(f"{len(self.errors)} invalid row(s); nothing imported")


class MixedCurrencyError(ValueError):
    """An account holds transactions in more than one currency."""
