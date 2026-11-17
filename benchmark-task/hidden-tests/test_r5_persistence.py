"""R5: strict mode, rollback, atomic save, file format, migration."""
import json
import os
from decimal import Decimal

import pytest

from ledgerkit import ImportReport, LedgerStore, import_file
from ledgerkit.errors import ErrorCode, ImportValidationError

H = "account,date,amount,currency,description,id\n"
GOOD = "chk,2024-01-01,10.00,USD,a,T1\n"


def test_report_fields_and_aliases(write_csv):
    r = import_file(write_csv(H + GOOD + "chk,bad,1,USD,x,\n", raw=True), LedgerStore())
    assert isinstance(r, ImportReport)
    assert (r.imported, r.duplicates, r.rejected, r.skipped) == (1, 0, 1, 1)
    with pytest.raises(AttributeError):
        r.rejected = 5


def test_errors_sorted_by_line(write_csv):
    r = import_file(
        write_csv(H + "chk,2024-01-01,1.00,USD,a,T1\nchk,bad,1,USD,x,\nchk,2024-01-01,1.00,USD,a,T1\nchk,2024-01-01,1.0001,USD,x,\n", raw=True),
        LedgerStore(),
    )
    assert [e.line for e in r.errors] == [3, 4, 5]


def test_positional_signature_still_works(write_csv):
    assert import_file(write_csv(H + GOOD, raw=True), LedgerStore()).imported == 1


def test_strict_is_keyword_only(write_csv):
    with pytest.raises(TypeError):
        import_file(write_csv(H + GOOD, raw=True), LedgerStore(), True)


def test_strict_aborts_without_changes(write_csv, store_path):
    import_file(write_csv(H + GOOD, raw=True), LedgerStore(store_path))
    before_bytes = store_path.read_bytes()
    store = LedgerStore(store_path)
    before = store.all()
    bad = write_csv(H + "chk,2024-01-02,5.00,USD,b,T2\nchk,bad,1,USD,x,\nchk,2024-01-03,1,XYZ,x,\n", raw=True)
    with pytest.raises(ImportValidationError) as info:
        import_file(bad, store, strict=True)
    assert [(e.line, e.code) for e in info.value.errors] == [(3, ErrorCode.INVALID_DATE), (4, ErrorCode.UNKNOWN_CURRENCY)]
    assert store.all() == before
    assert store_path.read_bytes() == before_bytes


def test_strict_success_imports(write_csv, store_path):
    r = import_file(write_csv(H + GOOD, raw=True), LedgerStore(store_path), strict=True)
    assert r.imported == 1 and len(LedgerStore(store_path)) == 1


def test_save_failure_rolls_back_memory(write_csv, store_path, monkeypatch):
    store = LedgerStore(store_path)
    import_file(write_csv(H + GOOD, raw=True), store)
    before = store.all()

    def boom(self):
        raise OSError("disk full")

    monkeypatch.setattr(LedgerStore, "save", boom)
    with pytest.raises(OSError, match="disk full"):
        import_file(write_csv(H + "chk,2024-02-01,1.00,USD,new,T9\n", raw=True), store)
    assert store.all() == before


def test_atomic_save_preserves_file_on_replace_failure(store_path, write_csv, monkeypatch):
    import_file(write_csv(H + GOOD, raw=True), LedgerStore(store_path))
    original = store_path.read_bytes()
    listing = sorted(os.listdir(store_path.parent))

    def bad_replace(src, dst):
        raise OSError("replace failed")

    monkeypatch.setattr(os, "replace", bad_replace)
    store = LedgerStore(store_path)
    with pytest.raises(OSError):
        import_file(write_csv(H + "chk,2024-02-01,1.00,USD,new,T9\n", "late.csv", raw=True), store)
    monkeypatch.undo()
    assert store_path.read_bytes() == original
    assert sorted(os.listdir(store_path.parent)) == sorted(listing + ["late.csv"])


def test_atomic_save_preserves_file_on_write_failure(store_path, write_csv, monkeypatch):
    import_file(write_csv(H + GOOD, raw=True), LedgerStore(store_path))
    original = store_path.read_bytes()
    listing = sorted(os.listdir(store_path.parent))
    real_fsync = os.fsync

    def bad_fsync(fd):
        raise OSError("io error")

    monkeypatch.setattr(os, "fsync", bad_fsync)
    store = LedgerStore(store_path)
    store.add(store.all()[0])
    try:
        store.save()
    except OSError:
        pass
    else:  # implementation may not fsync; then the write must simply have succeeded
        monkeypatch.setattr(os, "fsync", real_fsync)
        return
    monkeypatch.undo()
    assert store_path.read_bytes() == original
    assert sorted(os.listdir(store_path.parent)) == listing


def test_uses_os_replace(store_path, write_csv, monkeypatch):
    calls = []
    real = os.replace

    def spy(src, dst):
        calls.append((os.path.dirname(os.path.abspath(src)), os.path.abspath(dst)))
        return real(src, dst)

    monkeypatch.setattr(os, "replace", spy)
    import_file(write_csv(H + GOOD, raw=True), LedgerStore(store_path))
    assert calls and calls[-1] == (str(store_path.parent.resolve()), str(store_path.resolve()))


def test_version2_format_on_disk(store_path, write_csv):
    import_file(write_csv(H + "chk,2024-01-01,-12.50,USD,a,T1\nw,2024-01-01,1500,JPY,b,\n", raw=True), LedgerStore(store_path))
    data = json.loads(store_path.read_text())
    assert data["version"] == 2
    t0, t1 = data["transactions"]
    assert t0["amount"] == "-12.50" and isinstance(t0["amount"], str)
    assert t1["amount"] == "1500"
    assert t0["date"] == "2024-01-01" and t0["external_id"] == "T1"


def test_round_trip_preserves_decimal(store_path, write_csv):
    import_file(write_csv(H + "chk,2024-01-01,0.10,USD,a,\n", raw=True), LedgerStore(store_path))
    (t,) = LedgerStore(store_path).all()
    assert t.amount == Decimal("0.10") and str(t.amount) == "0.10"


def test_legacy_migration(store_path):
    legacy = [
        {"account": "chk", "date": "2024-01-01", "amount": 0.1, "currency": "USD", "description": "a", "external_id": None},
        {"account": "chk", "date": "2024-01-02", "amount": -12.5, "currency": "USD", "description": "b", "external_id": "T1"},
        {"account": "w", "date": "2024-01-02", "amount": 1500.0, "currency": "JPY", "description": "c", "external_id": None},
    ]
    store_path.write_text(json.dumps(legacy))
    store = LedgerStore(store_path)
    assert [str(t.amount) for t in store.all()] == ["0.10", "-12.50", "1500"]
    store.save()
    data = json.loads(store_path.read_text())
    assert data["version"] == 2
    assert [t["amount"] for t in data["transactions"]] == ["0.10", "-12.50", "1500"]


def test_legacy_file_written_by_starter_reimport_is_idempotent(store_path, write_csv):
    legacy = [{"account": "chk", "date": "2024-03-02", "amount": -4.5, "currency": "USD", "description": "Coffee", "external_id": None}]
    store_path.write_text(json.dumps(legacy))
    r = import_file(write_csv(H + "chk,2024-03-02,-4.50,USD,Coffee,\n", raw=True), LedgerStore(store_path))
    assert (r.imported, r.duplicates) == (0, 1)


def test_future_version_rejected(store_path):
    store_path.write_text(json.dumps({"version": 3, "transactions": []}))
    with pytest.raises(ValueError):
        LedgerStore(store_path)


def test_file_error_leaves_store_untouched(store_path, write_csv):
    from ledgerkit.errors import ImportFileError

    import_file(write_csv(H + GOOD, raw=True), LedgerStore(store_path))
    original = store_path.read_bytes()
    store = LedgerStore(store_path)
    with pytest.raises(ImportFileError):
        import_file(write_csv("foo,bar\n1,2\n", raw=True), store)
    assert len(store) == 1 and store_path.read_bytes() == original


def test_legacy_conversion_goes_via_str_and_half_even(store_path):
    legacy = [
        {"account": "chk", "date": "2024-01-01", "amount": 2.675, "currency": "USD", "description": "a", "external_id": None},
        {"account": "chk", "date": "2024-01-01", "amount": 0.125, "currency": "USD", "description": "b", "external_id": None},
        {"account": "chk", "date": "2024-01-01", "amount": -0.0, "currency": "USD", "description": "c", "external_id": None},
    ]
    store_path.write_text(json.dumps(legacy))
    amounts = [t.amount for t in LedgerStore(store_path).all()]
    assert [str(a) for a in amounts] == ["2.68", "0.12", "0.00"]
    assert not amounts[2].is_signed()
