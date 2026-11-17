"""R3: header handling, error model, line numbers, precedence."""
import dataclasses
from enum import Enum

import pytest

from ledgerkit import LedgerStore, import_file
from ledgerkit.errors import ErrorCode, ImportFileError, ImportValidationError, RowError


def test_error_code_members():
    assert issubclass(ErrorCode, str) and issubclass(ErrorCode, Enum)
    assert [m.name for m in ErrorCode] == [
        "MALFORMED_ROW", "MISSING_FIELD", "INVALID_DATE", "UNKNOWN_CURRENCY",
        "INVALID_AMOUNT", "PRECISION_EXCEEDED", "DUPLICATE_ID_IN_FILE",
    ]
    assert all(m.value == m.name for m in ErrorCode)


def test_row_error_shape():
    err = RowError(line=2, code=ErrorCode.INVALID_DATE, field="date", message="m")
    assert [f.name for f in dataclasses.fields(RowError)] == ["line", "code", "field", "message"]
    with pytest.raises(dataclasses.FrozenInstanceError):
        err.line = 3


def test_validation_error_has_errors_attr():
    e = ImportValidationError([RowError(3, ErrorCode.INVALID_DATE, "date", "m")])
    assert isinstance(e, Exception) and e.errors[0].line == 3


def test_header_case_whitespace_and_extra_columns(write_csv):
    path = write_csv(
        """
         Account , DATE,Amount,Currency ,Description,Memo,ID
        chk,2024-01-01,1.00,USD,Coffee,ignored,T1
        """
    )
    store = LedgerStore()
    report = import_file(path, store)
    assert report.errors == []
    (t,) = store.all()
    assert (t.account, t.external_id, t.description) == ("chk", "T1", "Coffee")


@pytest.mark.parametrize("header", ["account,date,amount,currency", "account,date,amount,description"])
def test_missing_header_column(write_csv, store_path, header):
    path = write_csv(header + "\nchk,2024-01-01,1.00,USD\n", raw=True)
    store = LedgerStore(store_path)
    with pytest.raises(ImportFileError):
        import_file(path, store)
    assert len(store) == 0
    assert not store_path.exists()


def test_empty_file(write_csv, store_path):
    path = write_csv("", raw=True)
    with pytest.raises(ImportFileError):
        import_file(path, LedgerStore(store_path))
    assert not store_path.exists()


def test_line_numbers_count_blank_lines(write_csv):
    content = (
        "account,date,amount,currency,description\n"   # 1
        "chk,2024-01-01,1.00,USD,ok\n"                 # 2
        "\n"                                           # 3
        "chk,bad,1.00,USD,x\n"                         # 4
        "\n"                                           # 5
        "\n"                                           # 6
        "chk,2024-01-01,zz,USD,x\n"                    # 7
    )
    report = import_file(write_csv(content, raw=True), LedgerStore())
    assert [(e.line, e.code) for e in report.errors] == [(4, ErrorCode.INVALID_DATE), (7, ErrorCode.INVALID_AMOUNT)]
    assert report.imported == 1


def test_line_number_is_record_start_for_multiline_field(write_csv):
    content = (
        "account,date,amount,currency,description\n"   # 1
        'chk,2024-01-01,1.00,USD,"two\nlines"\n'       # 2-3
        "chk,2024-01-01,1.00,EUR,\"also\nmulti\",x\n"   # 4-5 (too many fields)
        "chk,nope,1.00,USD,x\n"                        # 6
    )
    report = import_file(write_csv(content, raw=True), LedgerStore())
    assert [(e.line, e.code) for e in report.errors] == [(4, ErrorCode.MALFORMED_ROW), (6, ErrorCode.INVALID_DATE)]


@pytest.mark.parametrize("row", ["chk,2024-01-01,1.00,USD", "chk,2024-01-01,1.00,USD,x,extra"])
def test_malformed_row(write_csv, row):
    path = write_csv("account,date,amount,currency,description\n" + row + "\n", raw=True)
    report = import_file(path, LedgerStore())
    assert [(e.code, e.field) for e in report.errors] == [(ErrorCode.MALFORMED_ROW, None)]


@pytest.mark.parametrize(
    "row,code,field",
    [
        (",bad,zz,XYZ,x", ErrorCode.MISSING_FIELD, "account"),
        ("chk, ,zz,XYZ,x", ErrorCode.MISSING_FIELD, "date"),
        ("chk,bad,,,x", ErrorCode.MISSING_FIELD, "amount"),
        ("chk,bad,zz,,x", ErrorCode.MISSING_FIELD, "currency"),
        ("chk,bad,zz,XYZ,x", ErrorCode.INVALID_DATE, "date"),
        ("chk,2024-01-01,zz,XYZ,x", ErrorCode.UNKNOWN_CURRENCY, "currency"),
        ("chk,2024-01-01,1.234x,USD,x", ErrorCode.INVALID_AMOUNT, "amount"),
        ("chk,2024-01-01,1.234,USD,x", ErrorCode.PRECISION_EXCEEDED, "amount"),
    ],
)
def test_precedence_one_error_per_row(write_csv, row, code, field):
    path = write_csv("account,date,amount,currency,description\n" + row + "\n", raw=True)
    report = import_file(path, LedgerStore())
    assert [(e.line, e.code, e.field) for e in report.errors] == [(2, code, field)]


def test_empty_description_allowed_and_trimmed(write_csv):
    path = write_csv("account,date,amount,currency,description\nchk,2024-01-01,1.00,USD,\nchk,2024-01-02,1.00,USD,  hi  \n", raw=True)
    store = LedgerStore()
    report = import_file(path, store)
    assert report.errors == []
    assert [t.description for t in store.all()] == ["", "hi"]


def test_messages_are_nonempty(write_csv):
    path = write_csv("account,date,amount,currency,description\nchk,bad,1,USD,x\n", raw=True)
    assert import_file(path, LedgerStore()).errors[0].message.strip()
