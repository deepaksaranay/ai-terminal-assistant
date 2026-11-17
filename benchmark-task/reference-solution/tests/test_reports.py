from datetime import date

from ledgerkit import LedgerStore, Transaction, balances


def test_balances_per_account():
    store = LedgerStore()
    store.add(Transaction("checking", date(2024, 1, 1), 200.0, "USD", "Pay"))
    store.add(Transaction("checking", date(2024, 1, 2), -50.0, "USD", "Shop"))
    store.add(Transaction("savings", date(2024, 1, 3), 75.0, "USD", "Save"))
    result = balances(store)
    assert result["checking"] == 150.0
    assert result["savings"] == 75.0
