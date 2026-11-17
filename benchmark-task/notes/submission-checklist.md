# Submission checklist

### Task design
- [x] Real, understandable engineering problem (bank-statement import hardening)
- [x] Specific objective, with requirements R1–R7
- [x] Explicit constraints: stdlib only, existing tests untouched, public names kept
- [x] Every acceptance criterion is testable and mapped (`acceptance-matrix.md`)
- [x] No hidden assumptions; ambiguities found while authoring were written into the spec

### Repository
- [x] Starter repo complete and runnable; baseline 6/6 pass
- [x] No secrets, credentials, personal data or network dependencies
- [x] No unrelated files in the task package

### Reference solution
- [x] Meets R1–R7; `solution.patch` reproduces it exactly
- [x] Existing behaviour preserved (original tests unmodified)

### Tests and reproducibility
- [x] Normal, boundary, invalid, regression, interaction and failure cases
- [x] Fail-to-pass confirmed (starter fails, reference passes)
- [x] Mutation check: 20/20 wrong solutions rejected
- [x] Clean-venv validation script passes

### Before a real submission (pending official info)
- [ ] Re-map onto the official G2i/BenchPress template and folder names
- [ ] Confirm whether hidden tests may live alongside the task, or must be uploaded separately
- [ ] Confirm the Python version and Docker requirement; add a Dockerfile if one is required
- [ ] Confirm AI-assistant usage rules and any disclosure required
- [ ] Save the submission ID and track the revision deadline
