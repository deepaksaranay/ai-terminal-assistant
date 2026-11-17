"""R4: id identity, fingerprints, overlap-safe re-import."""
from datetime import date
from decimal import Decimal

from ledgerkit import LedgerStore, Transaction, balances, import_file
from ledgerkit.errors import ErrorCode

H = "account,date,amount,currency,description,id\n"


def test_reimport_same_file_is_noop(write_csv, store_path):
    path = write_csv(
        H
        + "chk,2024-03-01,2500.00,USD,Salary,TX1\n"
        + "chk,2024-03-02,-4.50,USD,Coffee,\n"
        + "chk,2024-03-02,-4.50,USD,Coffee,\n",
        raw=True,
    )
    first = import_file(path, LedgerStore(store_path))
    assert (first.imported, first.duplicates) == (3, 0)
    before = balances(LedgerStore(store_path))
    second = import_file(path, LedgerStore(store_path))
    assert (second.imported, second.duplicates, second.rejected) == (0, 3, 0)
    store = LedgerStore(store_path)
    assert len(store) == 3
    assert balances(store) == before == {"chk": Decimal("2491.00")}


def test_identical_rows_in_one_file_are_both_kept(write_csv):
    path = write_csv(H + "chk,2024-03-02,-4.50,USD,Coffee,\n" * 3, raw=True)
    store = LedgerStore()
    assert import_file(path, store).imported == 3
    assert len(store) == 3


def test_overlapping_exports(write_csv, store_path):
    a = write_csv(H + "chk,2024-03-02,-4.50,USD,Coffee,\nchk,2024-03-02,-4.50,USD,Coffee,\nchk,2024-03-10,100.00,USD,Pay,P1\n", raw=True)
    b = write_csv(
        H
        + "chk,2024-03-02,-4.50,USD,Coffee,\n"
        + "chk,2024-03-02,-4.50,USD,Coffee,\n"
        + "chk,2024-03-02,-4.50,USD,Coffee,\n"   # genuinely new third coffee
        + "chk,2024-03-10,100.00,USD,Pay,P1\n"
        + "chk,2024-03-20,-9.99,USD,Book,\n",
        raw=True,
    )
    import_file(a, LedgerStore(store_path))
    r = import_file(b, LedgerStore(store_path))
    assert (r.imported, r.duplicates) == (2, 3)
    assert len(LedgerStore(store_path)) == 5


def test_fingerprint_normalizes_description(write_csv):
    store = LedgerStore()
    import_file(write_csv(H + "chk,2024-03-02,-4.50,USD,Corner   Cafe,\n", raw=True), store)
    r = import_file(write_csv(H + "chk,2024-03-02,-4.5,usd,  CORNER cafe ,\n", raw=True), store)
    assert (r.imported, r.duplicates) == (0, 1)


def test_fingerprint_distinguishes_fields(write_csv):
    store = LedgerStore()
    import_file(write_csv(H + "chk,2024-03-02,-4.50,USD,Coffee,\n", raw=True), store)
    r = import_file(
        write_csv(
            H
            + "sav,2024-03-02,-4.50,USD,Coffee,\n"
            + "chk,2024-03-03,-4.50,USD,Coffee,\n"
            + "chk,2024-03-02,-4.51,USD,Coffee,\n"
            + "chk,2024-03-02,-4.50,EUR,Coffee,\n"
            + "chk,2024-03-02,-4.50,USD,Tea,\n",
            raw=True,
        ),
        store,
    )
    assert (r.imported, r.duplicates) == (5, 0)


def test_last_occurrences_are_added(write_csv):
    store = LedgerStore()
    import_file(write_csv(H + "chk,2024-03-02,-4.50,USD,coffee,\n", raw=True), store)
    r = import_file(
        write_csv(H + "chk,2024-03-02,-4.50,USD,COFFEE,\nchk,2024-03-02,-4.50,USD,Coffee,\n", raw=True),
        store,
    )
    assert (r.imported, r.duplicates) == (1, 1)
    assert [t.description for t in store.all()] == ["coffee", "Coffee"]


def test_new_rows_keep_file_order(write_csv):
    store = LedgerStore()
    path = write_csv(
        H + "chk,2024-01-03,1.00,USD,c,C\nchk,2024-01-01,1.00,USD,a,\nchk,2024-01-02,1.00,USD,b,B\nchk,2024-01-01,2.00,USD,d,\n",
        raw=True,
    )
    import_file(path, store)
    assert [t.description for t in store.all()] == ["c", "a", "b", "d"]


def test_id_duplicate_against_store_is_not_error(write_csv):
    store = LedgerStore()
    import_file(write_csv(H + "chk,2024-01-01,1.00,USD,a,T1\n", raw=True), store)
    r = import_file(write_csv(H + "chk,2024-02-02,9.00,USD,changed,T1\n", raw=True), store)
    assert (r.imported, r.duplicates, r.errors) == (0, 1, [])
    assert store.all()[0].description == "a"


def test_id_is_scoped_per_account(write_csv):
    store = LedgerStore()
    import_file(write_csv(H + "chk,2024-01-01,1.00,USD,a,T1\n", raw=True), store)
    r = import_file(write_csv(H + "sav,2024-01-01,1.00,USD,a,T1\n", raw=True), store)
    assert r.imported == 1


def test_duplicate_id_in_file(write_csv):
    store = LedgerStore()
    r = import_file(
        write_csv(H + "chk,2024-01-01,1.00,USD,a,T1\nchk,2024-01-02,2.00,USD,b,T2\nchk,2024-01-05,7.00,USD,other,T1\n", raw=True),
        store,
    )
    assert r.imported == 2
    assert [(e.line, e.code, e.field) for e in r.errors] == [(4, ErrorCode.DUPLICATE_ID_IN_FILE, "id")]
    assert {t.description for t in store.all()} == {"a", "b"}


def test_rejected_row_does_not_claim_id(write_csv):
    store = LedgerStore()
    r = import_file(write_csv(H + "chk,bad,1.00,USD,a,T1\nchk,2024-01-02,2.00,USD,b,T1\n", raw=True), store)
    assert [e.code for e in r.errors] == [ErrorCode.INVALID_DATE]
    assert r.imported == 1


def test_duplicate_id_in_file_even_if_stored(write_csv):
    store = LedgerStore()
    import_file(write_csv(H + "chk,2024-01-01,1.00,USD,a,T1\n", raw=True), store)
    r = import_file(write_csv(H + "chk,2024-01-01,1.00,USD,a,T1\nchk,2024-01-01,1.00,USD,a,T1\n", raw=True), store)
    assert (r.imported, r.duplicates) == (0, 1)
    assert [e.code for e in r.errors] == [ErrorCode.DUPLICATE_ID_IN_FILE]


def test_id_rows_and_idless_rows_never_match(write_csv):
    store = LedgerStore()
    import_file(write_csv(H + "chk,2024-01-01,1.00,USD,a,T1\n", raw=True), store)
    r = import_file(write_csv(H + "chk,2024-01-01,1.00,USD,a,\n", raw=True), store)
    assert r.imported == 1
    store2 = LedgerStore()
    import_file(write_csv(H + "chk,2024-01-01,1.00,USD,a,\n", raw=True), store2)
    r2 = import_file(write_csv(H + "chk,2024-01-01,1.00,USD,a,T9\n", raw=True), store2)
    assert r2.imported == 1


def test_fingerprint_counts_existing_manual_transactions(write_csv):
    store = LedgerStore()
    store.add(Transaction("chk", date(2024, 1, 1), Decimal("1.00"), "USD", "a"))
    r = import_file(write_csv(H + "chk,2024-01-01,1.00,USD,A,\nchk,2024-01-01,1.00,USD,a,\n", raw=True), store)
    assert (r.imported, r.duplicates) == (1, 1)


def test_whitespace_only_id_is_no_id(write_csv):
    store = LedgerStore()
    import_file(write_csv(H + "chk,2024-01-01,1.00,USD,a,  \n", raw=True), store)
    assert store.all()[0].external_id is None
