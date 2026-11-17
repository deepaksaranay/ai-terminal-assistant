from ledgerkit.cli import main


def test_cli_import_and_balance(write_csv, tmp_path, capsys):
    path = write_csv(
        """
        account,date,amount,currency,description
        checking,2024-01-01,100.00,USD,Deposit
        checking,2024-01-02,-30.00,USD,Dinner
        """
    )
    store = str(tmp_path / "ledger.json")
    assert main(["import", str(path), "--store", store]) == 0
    assert main(["balance", "--store", store]) == 0
    out = capsys.readouterr().out
    assert "checking" in out
    assert "70.00" in out
