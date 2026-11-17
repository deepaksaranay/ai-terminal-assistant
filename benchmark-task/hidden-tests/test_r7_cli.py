"""R7: CLI output and exit codes."""
import json

from ledgerkit.cli import main

H = "account,date,amount,currency,description,id\n"


def test_import_success(write_csv, store_path, capsys):
    path = write_csv(H + "chk,2024-01-01,10.00,USD,a,T1\n", raw=True)
    assert main(["import", str(path), "--store", str(store_path)]) == 0
    out, err = capsys.readouterr()
    assert out.strip().splitlines() == ["imported=1 duplicates=0 rejected=0"]
    assert err == ""


def test_import_reimport_counts(write_csv, store_path, capsys):
    path = write_csv(H + "chk,2024-01-01,10.00,USD,a,T1\nchk,2024-01-01,1.00,USD,b,\n", raw=True)
    main(["import", str(path), "--store", str(store_path)])
    capsys.readouterr()
    assert main(["import", str(path), "--store", str(store_path)]) == 0
    assert capsys.readouterr().out.strip() == "imported=0 duplicates=2 rejected=0"


def test_import_with_rejections(write_csv, store_path, capsys):
    path = write_csv(H + "chk,2024-01-01,10.00,USD,a,T1\nchk,bad,1,USD,x,\nchk,2024-01-01,1,XYZ,x,\n", raw=True)
    assert main(["import", str(path), "--store", str(store_path)]) == 2
    out, err = capsys.readouterr()
    assert out.strip() == "imported=1 duplicates=0 rejected=2"
    lines = err.strip().splitlines()
    assert lines[0].startswith("line 3: INVALID_DATE: ")
    assert lines[1].startswith("line 4: UNKNOWN_CURRENCY: ")


def test_strict_abort(write_csv, store_path, capsys):
    path = write_csv(H + "chk,2024-01-01,10.00,USD,a,T1\nchk,bad,1,USD,x,\n", raw=True)
    assert main(["import", str(path), "--store", str(store_path), "--strict"]) == 1
    out, err = capsys.readouterr()
    assert out == ""
    lines = err.strip().splitlines()
    assert lines[0].startswith("line 3: INVALID_DATE: ")
    assert lines[-1].startswith("error: ")
    assert not store_path.exists()


def test_missing_input_file(tmp_path, store_path, capsys):
    assert main(["import", str(tmp_path / "nope.csv"), "--store", str(store_path)]) == 1
    out, err = capsys.readouterr()
    assert out == "" and err.strip().splitlines()[-1].startswith("error: ")
    assert not store_path.exists()


def test_bad_header(write_csv, store_path, capsys):
    path = write_csv("a,b\n1,2\n", raw=True)
    assert main(["import", str(path), "--store", str(store_path)]) == 1
    assert capsys.readouterr().err.strip().startswith("error: ")
    assert not store_path.exists()


def test_balance_output(write_csv, store_path, capsys):
    path = write_csv(
        H
        + "wallet,2024-01-01,1500,JPY,a,\n"
        + "checking,2024-01-01,-12.5,USD,b,\n"
        + "checking,2024-01-02,3,EUR,c,\n"
        + "checking,2024-01-03,(0.25),USD,d,\n",
        raw=True,
    )
    main(["import", str(path), "--store", str(store_path)])
    capsys.readouterr()
    assert main(["balance", "--store", str(store_path)]) == 0
    assert capsys.readouterr().out.strip().splitlines() == [
        "checking EUR 3.00",
        "checking USD -12.75",
        "wallet JPY 1500",
    ]


def test_store_written_as_v2(write_csv, store_path):
    main(["import", str(write_csv(H + "chk,2024-01-01,1,USD,a,\n", raw=True)), "--store", str(store_path)])
    assert json.loads(store_path.read_text())["version"] == 2
