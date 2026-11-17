from ledgerkit import LedgerStore, import_file


def test_import_valid_file(write_csv, tmp_path):
    path = write_csv(
        """
        account,date,amount,currency,description,id
        checking,2024-01-01,100.00,USD,Deposit,T1
        checking,2024-01-02,-25.50,USD,Groceries,T2
        """
    )
    store = LedgerStore(tmp_path / "ledger.json")
    report = import_file(path, store)
    assert report.imported == 2
    assert report.skipped == 0
    assert len(store) == 2


def test_store_round_trip(write_csv, tmp_path):
    path = write_csv(
        """
        account,date,amount,currency,description
        checking,2024-01-01,100.00,USD,Deposit
        """
    )
    store_path = tmp_path / "ledger.json"
    import_file(path, LedgerStore(store_path))
    reloaded = LedgerStore(store_path)
    assert len(reloaded) == 1
    assert reloaded.all()[0].description == "Deposit"
