# Task: Make `ledgerkit` CSV imports correct, idempotent and atomic

## Context

`ledgerkit` is a small Python library and CLI. It imports bank-statement CSV
exports into a local JSON ledger and reports account balances. The repository
is in `starter-repo/`. Read its `README.md` first.

People use it by downloading a statement from their bank every few weeks and
running `ledgerkit import`. Bank exports overlap (one export covers
1–31 March, the next covers 15 March – 15 April), so the same transactions
often get imported more than once.

## Problem

The current importer has these defects:

1. **Money is stored as `float`.** Balances drift (`0.1 + 0.2`), and amounts
   such as `1,234.56` or the accounting form `(12.00)` are rejected.
2. **Bad rows are dropped silently.** The report only says `skipped=N`. It
   doesn't say which line failed or why.
3. **Re-importing duplicates data.** Importing the same or an overlapping
   statement twice doubles the balances.
4. **Saving is not atomic.** If the process fails while writing, the ledger
   file can be left truncated or corrupt.
5. **Balances ignore currency.** An account with USD and EUR rows sums them
   together.

## Objective

Implement requirements R1–R7 below. All of them are mandatory.

---

### R1. Amount and currency parsing

- `Transaction.amount` must be a `decimal.Decimal`. No `float` may appear
  anywhere in the money path: parsing, storage, persistence or reporting.
- Existing callers construct `Transaction` with `int`, `float` or `str`
  amounts. `Transaction` must coerce them to `Decimal` on construction.
  Convert floats via `Decimal(str(value))`, so `0.1` becomes `Decimal("0.1")`.
  Do not quantize at this point. A `bool`, or any other type, raises
  `TypeError`. A non-finite value such as NaN or Infinity raises `ValueError`.
- Create `ledgerkit/currencies.py` with `MINOR_UNITS: dict[str, int]`
  containing at least `USD: 2, EUR: 2, GBP: 2, INR: 2, JPY: 0, KWD: 3`.
- Currency codes are trimmed and case-insensitive, and stored uppercase. A code
  not in `MINOR_UNITS` is an `UNKNOWN_CURRENCY` error.
- These amount forms are accepted, with surrounding whitespace allowed:
  - an optional `+`/`-` sign, then at least one digit, then optionally `.`
    and at least one digit: `123`, `123.4`, `-123.45`, `+123.45`. So `.5`
    and `12.` are `INVALID_AMOUNT`.
  - thousands separators, only in correct groups of three: `1,234.56` and
    `12,345,678` are valid; `12,34.5`, `1,2345` and `,123` are `INVALID_AMOUNT`
  - accounting negatives: `(12.00)` means `-12.00`. A sign inside the
    parentheses, such as `(-5)`, is `INVALID_AMOUNT`.
- These forms are always `INVALID_AMOUNT`: scientific notation (`1e3`),
  `NaN`, `Infinity`, a currency symbol (`$5`), and anything else not listed above.
- If an amount has **more** decimal places than the currency allows, the row
  gets a `PRECISION_EXCEEDED` error. Examples: `1.234` USD, `5.5` JPY.
  Decimal places are counted as written, so `1.230` USD is also
  `PRECISION_EXCEEDED`.
  An amount with **fewer** decimal places is quantized to the currency's
  minor units: `5` USD becomes `Decimal("5.00")`, and `-0` becomes `0.00`
  (stored without a negative sign).

### R2. Date parsing

- Accepted formats: `YYYY-MM-DD` and `YYYY/MM/DD`, exactly 4-2-2 digits, with
  the same separator used twice.
- `2024-1-5`, `2024-01/05`, `05/01/2024` and impossible dates such as
  `2023-02-29` are all `INVALID_DATE`.

### R3. Row validation and error reporting

- Header names are trimmed and case-insensitive. Unknown extra columns are
  ignored. The `id` column is optional.
- If the header is missing any of `account, date, amount, currency,
  description`, or the file is empty, `import_file` raises
  `ledgerkit.errors.ImportFileError`. Nothing is written in that case.
- `account`, `date`, `amount` and `currency` must be non-empty after
  trimming. `description` may be empty. Description whitespace is trimmed.
- Create `ledgerkit/errors.py` containing:
  - `class ErrorCode(str, Enum)` with exactly these members:
    `MALFORMED_ROW, MISSING_FIELD, INVALID_DATE, UNKNOWN_CURRENCY,
    INVALID_AMOUNT, PRECISION_EXCEEDED, DUPLICATE_ID_IN_FILE`.
    Each member's value equals its name.
  - `@dataclass(frozen=True) class RowError` with the fields `line: int`,
    `code: ErrorCode`, `field: str | None` and `message: str`.
  - `class ImportFileError(Exception)`.
  - `class ImportValidationError(Exception)` with an `errors: list[RowError]`
    attribute.
- `line` is the 1-based physical line number where the record starts. The
  header is line 1. Blank lines count toward the numbering but are otherwise
  ignored and do not produce errors.
- A row whose field count differs from the header's field count is
  `MALFORMED_ROW` (`field=None`).
- **Exactly one error per rejected row.** When several checks fail, report
  the first one in this order: `MALFORMED_ROW` → `MISSING_FIELD` (check
  fields in the order account, date, amount, currency) → `INVALID_DATE` →
  `UNKNOWN_CURRENCY` → `INVALID_AMOUNT` → `PRECISION_EXCEEDED` →
  `DUPLICATE_ID_IN_FILE`.
- `field` is the lowercase column name involved (`"amount"`, `"id"`, and so on).
  For `MALFORMED_ROW` it is `None`.

### R4. Idempotent, overlap-safe import

There are two identity rules.

**Rows with a non-empty `id`:** identity is `(account, id)`.
- If the store already holds a transaction with that identity, the row is
  counted in `duplicates`. It is not added and it is not an error.
- If the same identity appears again later **in the same file**, the later
  row is rejected with `DUPLICATE_ID_IN_FILE` (`field="id"`). The first
  occurrence is processed normally. This applies even when the row contents
  differ. Only rows that pass every other check claim an id: if an earlier row
  with the same id was rejected for another reason, it does not count.

**Rows without an `id`:** these use a *fingerprint*:
`(account, date, amount, currency, normalized description)`. Here `amount` is
the quantized `Decimal`, and the normalized description is casefolded with
internal whitespace collapsed to single spaces.
- Two identical rows in one file are real, separate transactions (two coffees
  on the same day). Both must be kept.
- On import, let `n` be how many valid rows in the file share a fingerprint,
  and `m` how many id-less transactions in the store already have it. Add
  `max(0, n - m)` of them and count `min(n, m)` as `duplicates`. When rows are
  added, add the **last** `n - m` occurrences in file order.
- Fingerprint matching only considers stored transactions **without** an
  `external_id`. Rows with an id never match id-less rows, and id-less rows
  never match rows with an id.

The result: importing the same file twice changes nothing the second time,
and importing an overlapping export adds only the new rows.

### R5. Strict mode, atomicity and persistence

- New signature: `import_file(path, store, *, strict: bool = False) -> ImportReport`.
  Existing positional calls must keep working.
- `ImportReport` fields:
  - `imported: int`
  - `duplicates: int`
  - `errors: list[RowError]`, sorted by line
  - read-only property `rejected == len(errors)`
  - read-only property `skipped == rejected`, kept for backward compatibility
- **Non-strict:** valid rows are imported and invalid rows are reported in
  `errors`. The store is saved once.
- **Strict:** if any row has an error, raise `ImportValidationError`. Its
  `errors` holds every row error in the file, sorted by line. The store must be
  completely unchanged, both in memory and on disk.
- If `store.save()` raises during `import_file`, the exception propagates and
  the in-memory store is restored to its exact pre-import state.
- `LedgerStore.save()` must be atomic. Write to a temporary file in the same
  directory, then `os.replace` it over the target. If anything fails, the
  previous file is left byte-for-byte intact and no temporary files remain in
  the directory.
- On-disk format version 2:
  `{"version": 2, "transactions": [ ... ]}`. Each transaction stores
  `amount` as a **string**, such as `"-12.50"`, and `date` as an ISO string.
- **Migration:** `LedgerStore` must still load the legacy format that the
  current code writes: a bare JSON list whose amounts are floats. Convert each
  float with `Decimal(str(value))` and quantize it to the currency's minor
  units using `ROUND_HALF_EVEN`, the `decimal` default. Legacy data is not
  rejected for extra precision, and `-0.0` loads as `0.00`. The next `save()` writes version 2.
- A file with `"version"` greater than 2 raises `ValueError` on load.

### R6. Balances

- `balances(store) -> dict[str, Decimal]` stays, keyed by account. If any
  account holds more than one currency, it raises
  `ledgerkit.errors.MixedCurrencyError`, which is a subclass of `ValueError`.
- New: `balances_by_currency(store) -> dict[tuple[str, str], Decimal]`, keyed
  by `(account, currency)`.
- Sums are exact and quantized to the currency's minor units.
- Export `balances_by_currency` from the `ledgerkit` package.

### R7. CLI

- `ledgerkit import FILE --store PATH [--strict]`
  - On success, stdout gets exactly one line:
    `imported=<n> duplicates=<n> rejected=<n>`
  - Each row error goes to stderr as `line <line>: <CODE>: <message>`.
  - Exit codes: `0` if there are no rejected rows, `2` if some rows were
    rejected in non-strict mode, and `1` for a strict-mode abort,
    `ImportFileError` or a missing input file. For exit code 1, stdout is
    empty, stderr ends with a line starting `error: `, and nothing is written
    to the store. A strict-mode abort also prints each row error, in the
    format above, before that `error: ` line.
- `ledgerkit balance --store PATH`
  - Prints one line per `(account, currency)`, sorted by account and then
    currency: `<account> <currency> <amount>`. The amount is printed at the
    currency's minor units, for example `checking USD -12.50` or
    `wallet JPY 1500`.
  - Exit code `0`.

---

## Constraints

- Python 3.11+, **standard library only**. Do not add runtime dependencies.
- Do not modify or delete the existing tests in `starter-repo/tests/`. They
  must keep passing.
- Keep these existing public names importable from `ledgerkit`:
  `ImportReport`, `LedgerStore`, `Transaction`, `balances` and `import_file`.
- `Transaction` stays a frozen dataclass with the same field names and order.
- No network access, and no files written outside the paths you are given.

## Acceptance criteria

The task is complete when:

1. `pytest` passes in `starter-repo/`, covering the existing tests plus any you add.
2. The hidden acceptance suite, which covers R1–R7, passes.
3. Re-importing any file a second time yields `imported=0` and leaves the
   balances unchanged.

## How to run

```bash
cd starter-repo
python -m pip install -e '.[dev]'
python -m pytest -q
```
