"""R1: Decimal amounts, currency table, amount grammar, precision."""
from datetime import date
from decimal import Decimal

import pytest

from ledgerkit import LedgerStore, Transaction, import_file
from ledgerkit.currencies import MINOR_UNITS
from ledgerkit.errors import ErrorCode


def _one(write_csv, amount, currency="USD"):
    path = write_csv(f"account,date,amount,currency,description\nchk,2024-01-01,\"{amount}\",{currency},x\n", raw=True)
    store = LedgerStore()
    report = import_file(path, store)
    return report, store


def test_minor_units_table():
    for code, units in {"USD": 2, "EUR": 2, "GBP": 2, "INR": 2, "JPY": 0, "KWD": 3}.items():
        assert MINOR_UNITS[code] == units


@pytest.mark.parametrize(
    "text,currency,expected",
    [
        ("123", "USD", "123.00"),
        ("123.4", "USD", "123.40"),
        ("-123.45", "USD", "-123.45"),
        ("+123.45", "USD", "123.45"),
        ("  42.10  ", "USD", "42.10"),
        ("1,234.56", "USD", "1234.56"),
        ("12,345,678", "USD", "12345678.00"),
        ("(12.00)", "USD", "-12.00"),
        ("(1,000)", "EUR", "-1000.00"),
        ("1500", "JPY", "1500"),
        ("1.234", "KWD", "1.234"),
        ("-0", "USD", "0.00"),
        ("0.10", "USD", "0.10"),
    ],
)
def test_valid_amounts(write_csv, text, currency, expected):
    report, store = _one(write_csv, text, currency)
    assert report.errors == []
    (txn,) = store.all()
    assert isinstance(txn.amount, Decimal)
    assert str(txn.amount) == expected


def test_negative_zero_has_no_sign(write_csv):
    _, store = _one(write_csv, "-0.00")
    assert not store.all()[0].amount.is_signed()


@pytest.mark.parametrize(
    "text",
    [".5", "12,34.5", "1,2345", ",123", "1e3", "NaN", "Infinity", "$5", "(-5)", "5-", "1 000", "12.", "--5", "abc", "(5"],
)
def test_invalid_amounts(write_csv, text):
    report, store = _one(write_csv, text)
    assert len(store) == 0
    assert [e.code for e in report.errors] == [ErrorCode.INVALID_AMOUNT]
    assert report.errors[0].field == "amount"


@pytest.mark.parametrize("text,currency", [("1.234", "USD"), ("5.5", "JPY"), ("1.230", "USD"), ("0.0001", "KWD")])
def test_precision_exceeded(write_csv, text, currency):
    report, store = _one(write_csv, text, currency)
    assert len(store) == 0
    assert [e.code for e in report.errors] == [ErrorCode.PRECISION_EXCEEDED]


@pytest.mark.parametrize("code", ["usd", " Usd "])
def test_currency_case_insensitive(write_csv, code):
    report, store = _one(write_csv, "1.00", code)
    assert report.errors == []
    assert store.all()[0].currency == "USD"


def test_unknown_currency(write_csv):
    report, store = _one(write_csv, "1.00", "XYZ")
    assert len(store) == 0
    assert report.errors[0].code == ErrorCode.UNKNOWN_CURRENCY
    assert report.errors[0].field == "currency"


def test_no_float_drift(write_csv):
    path = write_csv(
        """
        account,date,amount,currency,description
        chk,2024-01-01,0.10,USD,a
        chk,2024-01-02,0.20,USD,b
        """
    )
    store = LedgerStore()
    import_file(path, store)
    assert sum(t.amount for t in store.all()) == Decimal("0.30")


class TestTransactionCoercion:
    def test_float_goes_via_str(self):
        t = Transaction("a", date(2024, 1, 1), 0.1, "USD", "x")
        assert t.amount == Decimal("0.1") and isinstance(t.amount, Decimal)

    def test_int_and_str(self):
        assert Transaction("a", date(2024, 1, 1), 5, "USD", "x").amount == Decimal(5)
        assert Transaction("a", date(2024, 1, 1), "2.50", "USD", "x").amount == Decimal("2.50")

    def test_not_quantized_on_construction(self):
        assert str(Transaction("a", date(2024, 1, 1), "2.5", "USD", "x").amount) == "2.5"

    def test_bool_rejected(self):
        with pytest.raises(TypeError):
            Transaction("a", date(2024, 1, 1), True, "USD", "x")

    def test_other_type_rejected(self):
        with pytest.raises(TypeError):
            Transaction("a", date(2024, 1, 1), [1], "USD", "x")

    @pytest.mark.parametrize("value", [float("nan"), float("inf"), Decimal("NaN")])
    def test_non_finite_rejected(self, value):
        with pytest.raises(ValueError):
            Transaction("a", date(2024, 1, 1), value, "USD", "x")

    def test_still_frozen(self):
        import dataclasses
        t = Transaction("a", date(2024, 1, 1), 1, "USD", "x")
        with pytest.raises(dataclasses.FrozenInstanceError):
            t.amount = Decimal(2)
