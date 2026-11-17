# Practice benchmark task: `ledgerkit` import hardening

A complete long-horizon software-engineering practice task, built to rehearse
the G2i / BenchPress workflow. **This is not the official G2i template.**
Once the official template and rubric arrive, re-map these files onto them.

| Item | Value |
|---|---|
| Language / runtime | Python 3.11+ (validated on 3.13), stdlib only |
| Scope | 7 requirements (R1–R7) across 8 modules: parsing, validation, dedup, persistence, reporting, CLI |
| Starter size | ~200 LOC library; reference solution is ~620 LOC |
| Hidden tests | 127 (fail on starter, pass on reference) |
| Mutation check | 20/20 plausible wrong solutions rejected |
| Estimated effort | 3–5 hours for a strong engineer |

## Layout

```
benchmark-task/
├── task-instructions.md      ← the prompt given to the model / solver
├── starter-repo/             ← what the solver receives (6 existing tests, all pass)
├── reference-solution/       ← one correct implementation (full tree)
├── solution.patch            ← same solution as a diff against starter-repo
├── hidden-tests/             ← acceptance suite, one file per requirement
├── scripts/
│   ├── validate.sh           ← clean-venv end-to-end validation
│   └── mutation_check.py     ← proves the tests catch realistic wrong solutions
└── notes/
    ├── acceptance-matrix.md  ← requirement → tests traceability
    ├── validation-log.md     ← commands run and their results
    ├── submission-checklist.md
    └── questions-for-g2i.md
```

## Run it

```bash
cd benchmark-task
bash scripts/validate.sh            # full clean-state validation
python3 scripts/mutation_check.py   # test-suite strength check

# run hidden tests against any implementation tree:
PYTHONPATH=reference-solution python3 -m pytest -q hidden-tests
```

## Why this task is hard (what it measures)

- **Cross-cutting change:** swapping `float` for `Decimal` touches the model,
  parser, store, reports and CLI. Missing any one of them shows up as a failure.
- **Hidden compatibility trap:** the existing tests build `Transaction` with
  float amounts and compare balances to floats. They must keep passing unmodified.
- **Subtle algorithm:** multiset dedup (`max(0, n-m)`, last occurrences)
  must be idempotent and safe for overlapping exports. Naive set-based dedup
  either loses real repeated transactions or duplicates data.
- **Failure-path engineering:** strict mode with no partial writes, in-memory
  rollback, atomic `os.replace` with no stray temp files.
- **Data migration:** legacy float JSON must convert via `str()` with
  half-even rounding (`2.675 → 2.68`, while `Decimal(2.675)` would give `2.67`).
- **Precise error model:** exact error codes, precedence and physical line
  numbers, including blank lines and multi-line quoted fields.
