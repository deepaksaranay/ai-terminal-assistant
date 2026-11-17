from __future__ import annotations

import argparse
import sys

from .importer import import_file
from .reports import balances
from .store import LedgerStore


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ledgerkit")
    sub = parser.add_subparsers(dest="command", required=True)

    imp = sub.add_parser("import", help="import a CSV statement")
    imp.add_argument("file")
    imp.add_argument("--store", required=True)

    bal = sub.add_parser("balance", help="show balances per account")
    bal.add_argument("--store", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    store = LedgerStore(args.store)

    if args.command == "import":
        report = import_file(args.file, store)
        print(f"imported={report.imported} skipped={report.skipped}")
        return 0

    if args.command == "balance":
        for account, total in sorted(balances(store).items()):
            print(f"{account} {total:.2f}")
        return 0

    return 1  # pragma: no cover


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
