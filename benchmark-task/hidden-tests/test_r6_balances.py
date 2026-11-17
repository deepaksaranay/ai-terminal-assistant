"""R6: Decimal balances, per-currency totals, mixed-currency guard."""
from datetime import date
from decimal import Decimal

import pytest

import ledgerkit
from ledgerkit import LedgerStore, Transaction, balances, balances_by_currency
from ledgerkit.errors import MixedCurrencyError


def _store(*rows):
    s = LedgerStore()
    for acct, amt, cur in rows:
        s.add(Transaction(acct, date(2024, 1, 1), Decimal(amt), cur, "x"))
    return s


def test_exported():
    assert ledgerkit.balances_by_currency is balances_by_currency


def test_balances_exact_and_quantized():
    result = balances(_store(("a", "0.10", "USD"), ("a", "0.20", "USD"), ("b", "1500", "JPY")))
    assert result == {"a": Decimal("0.30"), "b": Decimal("1500")}
    assert str(result["a"]) == "0.30" and str(result["b"]) == "1500"
    assert all(isinstance(v, Decimal) for v in result.values())


def test_balances_quantize_coerced_values():
    s = LedgerStore()
    s.add(Transaction("a", date(2024, 1, 1), 5, "USD", "x"))
    assert str(balances(s)["a"]) == "5.00"


def test_mixed_currency_raises():
    with pytest.raises(MixedCurrencyError):
        balances(_store(("a", "1", "USD"), ("a", "1", "EUR")))
    assert issubclass(MixedCurrencyError, ValueError)


def test_balances_by_currency():
    result = balances_by_currency(_store(("a", "1.00", "USD"), ("a", "2.50", "EUR"), ("a", "-0.25", "USD"), ("b", "0.001", "KWD")))
    assert result == {("a", "USD"): Decimal("0.75"), ("a", "EUR"): Decimal("2.50"), ("b", "KWD"): Decimal("0.001")}
    assert str(result[("a", "EUR")]) == "2.50"


def test_empty_store():
    assert balances(LedgerStore()) == {} and balances_by_currency(LedgerStore()) == {}
