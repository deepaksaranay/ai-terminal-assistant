from datetime import date

from ledgerkit.parser import parse_row


def test_parse_valid_row():
    txn = parse_row(
        {
            "account": " checking ",
            "date": "2024-01-15",
            "amount": "-12.50",
            "currency": "usd",
            "description": " Lunch ",
            "id": "A1",
        }
    )
    assert txn is not None
    assert txn.account == "checking"
    assert txn.date == date(2024, 1, 15)
    assert txn.amount == -12.5
    assert txn.currency == "USD"
    assert txn.description == "Lunch"
    assert txn.external_id == "A1"


def test_parse_row_without_id():
    txn = parse_row(
        {
            "account": "checking",
            "date": "2024-01-15",
            "amount": "10",
            "currency": "USD",
            "description": "Refund",
        }
    )
    assert txn is not None
    assert txn.external_id is None
