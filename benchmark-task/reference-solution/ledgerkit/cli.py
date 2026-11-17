from __future__ import annotations

import argparse
import sys

from .errors import ImportFileError, ImportValidationError, RowError
from .importer import import_file
from .reports import balances_by_currency
from .store import LedgerStore


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ledgerkit")
    sub = parser.add_subparsers(dest="command", required=True)

    imp = sub.add_parser("import", help="import a CSV statement")
    imp.add_argument("file")
    imp.add_argument("--store", required=True)
    imp.add_argument("--strict", action="store_true",
                     help="abort without importing anything if any row is invalid")

    bal = sub.add_parser("balance", help="show balances per account and currency")
    bal.add_argument("--store", required=True)
    return parser


def _print_errors(errors: list[RowError]) -> None:
    for err in errors:
        print(f"line {err.line}: {err.code.value}: {err.message}", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    store = LedgerStore(args.store)

    if args.command == "import":
        try:
            report = import_file(args.file, store, strict=args.strict)
        except ImportValidationError as exc:
            _print_errors(exc.errors)
            print(f"error: {exc}", file=sys.stderr)
            return 1
        except (ImportFileError, FileNotFoundError, IsADirectoryError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        _print_errors(report.errors)
        print(f"imported={report.imported} duplicates={report.duplicates} rejected={report.rejected}")
        return 2 if report.rejected else 0

    if args.command == "balance":
        for (account, currency), total in sorted(balances_by_currency(store).items()):
            print(f"{account} {currency} {total}")
        return 0

    return 1  # pragma: no cover


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
