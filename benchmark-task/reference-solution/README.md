# ledgerkit

Small, dependency-free library + CLI that imports bank-statement CSV exports
into a local JSON ledger and reports account balances.

```bash
python -m ledgerkit import examples/statement.csv --store ledger.json
python -m ledgerkit balance --store ledger.json
```

## CSV format

Header row is required. Columns:

| column        | required | notes                                    |
|---------------|----------|------------------------------------------|
| `account`     | yes      | account name, e.g. `checking`            |
| `date`        | yes      | `YYYY-MM-DD`                             |
| `amount`      | yes      | signed number, negative = money out      |
| `currency`    | yes      | ISO-4217 code, e.g. `USD`                |
| `description` | yes      | free text                                |
| `id`          | no       | bank-provided transaction id             |

## Layout

```
ledgerkit/
  models.py    Transaction dataclass
  parser.py    CSV reading and row parsing
  store.py     JSON-file-backed transaction store
  importer.py  import_file(): CSV -> store
  reports.py   balance calculations
  cli.py       argparse entry point
```

## Development

```bash
pip install -e '.[dev]'
pytest
```
