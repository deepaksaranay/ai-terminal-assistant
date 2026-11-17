# Validation log

Date: 2026-11-17 · Environment: Linux, Python 3.13.18, pytest 9.2.0, clean venv per run.

## Baseline (starter-repo, before any change)

```
$ cd starter-repo && python -m pytest -q
6 passed
```
No failures existed before the change.

## Hidden suite vs. starter (must FAIL)

```
$ PYTHONPATH=starter-repo python -m pytest -q hidden-tests
6 errors  (collection fails: ledgerkit.currencies / ledgerkit.errors do not exist)
```

## Reference solution (must PASS)

```
$ cd reference-solution && python -m pytest -q          → 6 passed   (existing tests, unmodified)
$ PYTHONPATH=reference-solution python -m pytest -q hidden-tests → 127 passed
```

## Full clean-state run

```
$ bash scripts/validate.sh
ok    [starter-repo] existing tests: 6 passed
ok    [reference-solution] existing tests: 6 passed
ok    [starter] hidden suite result as expected (fail): 6 errors
ok    [reference] hidden suite result as expected (pass): 127 passed
ok    [reference] stdlib-only imports
ok    [patch] solution.patch applied to starter == reference-solution
ALL CHECKS PASSED
```

## Test-suite strength

```
$ python scripts/mutation_check.py
20/20 mutants handled; survivors: none
```

The first run had 2 survivors, "negative zero kept" and "legacy floats not via
str". I fixed them by adding `test_legacy_conversion_goes_via_str_and_half_even`
and stating `ROUND_HALF_EVEN` and the `-0.0` behaviour explicitly in R5.

## Spec fixes made during authoring

1. The existing `test_reports.py` constructs `Transaction` with floats. I added
   an explicit R1 coercion rule so that this hidden requirement is stated rather
   than left as a trap.
2. Added "decimal places are counted as written" (`1.230` USD) to R1.
3. Added "only rows that pass every other check claim an id" to R4.
4. Defined the stdout and stderr content for CLI exit code 1 in R7.
5. Stated the rounding mode for legacy migration in R5.
