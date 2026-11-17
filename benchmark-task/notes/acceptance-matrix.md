# Acceptance matrix

Each requirement in `task-instructions.md` maps to the hidden tests that prove it.

| Req | Behaviour | Test file | Tests | Key cases |
|---|---|---|---|---|
| R1 | Decimal amounts, currency table, amount grammar, precision, `Transaction` coercion | `test_r1_amounts.py` | 47 | thousands groups, `(12.00)`, `-0`→`0.00`, `1e3`/`NaN`/`$5` rejected, `1.230` USD exceeds precision, `0.1+0.2==0.30`, float→`Decimal(str())`, bool → TypeError |
| R2 | Two date formats, strict 4-2-2, real calendar dates | `test_r2_dates.py` | 13 | leap day, `2023-02-29`, mixed separators, non-padded |
| R3 | Header rules, error model, line numbers, precedence | `test_r3_validation.py` | 21 | enum shape, frozen `RowError`, missing header → no file written, blank lines and multi-line records, one error per row in precedence order |
| R4 | id identity, fingerprint multiset dedup | `test_r4_dedup.py` | 15 | re-import no-op, 3 identical coffees kept, overlapping exports, last-occurrence rule, in-file duplicate id, rejected row doesn't claim id, id/id-less isolation |
| R5 | Strict mode, rollback, atomic save, v2 format, migration | `test_r5_persistence.py` | 17 | strict leaves bytes identical, save failure restores memory, `os.replace` failure leaves file and directory clean, legacy floats `2.675→2.68`, `version: 3` → ValueError |
| R6 | Decimal balances, per-currency totals | `test_r6_balances.py` | 6 | exact quantized sums, `MixedCurrencyError` ⊂ `ValueError`, package export |
| R7 | CLI output and exit codes | `test_r7_cli.py` | 8 | `0/2/1` exit codes, stderr format, strict abort writes nothing, sorted `account currency amount` lines |
| — | Regression: original behaviour | `starter-repo/tests/` | 6 | must pass unmodified |

## Mutation check (`scripts/mutation_check.py`)

These are plausible wrong implementations, and the hidden suite rejects every one:

float parsing · first-occurrence dedup · set-based dedup · id rows matching
fingerprints · no in-file duplicate-id check · no rollback · non-atomic save ·
leaked temp file · swapped precedence · lenient thousands separators · trailing
zeros ignored · negative zero kept · mixed currencies summed · legacy
`Decimal(float)` · future version accepted · blank lines not counted · strict
mode ignored · CLI exit 0 on rejects · `Decimal(float)` in the model · bool accepted.
