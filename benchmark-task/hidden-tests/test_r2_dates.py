"""R2: date formats."""
from datetime import date

import pytest

from ledgerkit import LedgerStore, import_file
from ledgerkit.errors import ErrorCode


def _import_date(write_csv, text):
    path = write_csv(f"account,date,amount,currency,description\nchk,{text},1.00,USD,x\n", raw=True)
    store = LedgerStore()
    return import_file(path, store), store


@pytest.mark.parametrize("text", ["2024-03-05", "2024/03/05", " 2024-03-05 "])
def test_valid_dates(write_csv, text):
    report, store = _import_date(write_csv, text)
    assert report.errors == []
    assert store.all()[0].date == date(2024, 3, 5)


def test_leap_day_valid(write_csv):
    report, store = _import_date(write_csv, "2024-02-29")
    assert report.errors == [] and store.all()[0].date == date(2024, 2, 29)


@pytest.mark.parametrize(
    "text", ["2024-1-5", "2024-01/05", "05/01/2024", "2023-02-29", "2024-13-01", "2024-00-10", "24-01-05", "2024.01.05", "20240105"]
)
def test_invalid_dates(write_csv, text):
    report, store = _import_date(write_csv, text)
    assert len(store) == 0
    assert [(e.code, e.field) for e in report.errors] == [(ErrorCode.INVALID_DATE, "date")]
