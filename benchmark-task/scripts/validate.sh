#!/usr/bin/env bash
# Clean-state validation:
#   1. starter-repo: existing tests pass, hidden suite FAILS (task is not pre-solved)
#   2. reference-solution: existing tests + hidden suite PASS
#   3. reference-solution: no third-party runtime imports
#   4. solution.patch applies cleanly to starter-repo and reproduces the reference
# Usage: bash scripts/validate.sh   (from benchmark-task/)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

python3 -m venv "$WORK/venv"
# shellcheck disable=SC1091
source "$WORK/venv/bin/activate"
python -m pip install -q --upgrade pip >/dev/null
python -m pip install -q "pytest>=8.0" >/dev/null
echo "python: $(python --version)  pytest: $(python -m pytest --version 2>&1 | head -1)"

run_suite() {  # $1=label $2=repo-copy $3=expect(pass|fail)
  local label="$1" repo="$2" expect="$3"
  cp -r "$ROOT/hidden-tests" "$repo/hidden_tests"
  set +e
  (cd "$repo" && python -m pytest -q -p no:cacheprovider hidden_tests > "$WORK/$label.log" 2>&1)
  local rc=$?
  set -e
  local summary; summary="$(tail -1 "$WORK/$label.log")"
  if [[ "$expect" == pass && $rc -ne 0 ]] || [[ "$expect" == fail && $rc -eq 0 ]]; then
    echo "FAIL  [$label] hidden suite expected to $expect: $summary"; cat "$WORK/$label.log"; exit 1
  fi
  echo "ok    [$label] hidden suite result as expected (${expect}): $summary"
}

for name in starter-repo reference-solution; do
  cp -r "$ROOT/$name" "$WORK/$name"
  find "$WORK/$name" -name __pycache__ -prune -exec rm -rf {} +
  (cd "$WORK/$name" && python -m pip install -q -e . >/dev/null 2>&1)
  (cd "$WORK/$name" && python -m pytest -q -p no:cacheprovider tests | tail -1 | sed "s/^/ok    [$name] existing tests: /")
  python -m pip uninstall -q -y ledgerkit >/dev/null
done

run_suite starter   "$WORK/starter-repo"       fail
run_suite reference "$WORK/reference-solution" pass

# stdlib-only check
python - "$ROOT/reference-solution/ledgerkit" <<'PY'
import ast, sys, pathlib
allowed = set(sys.stdlib_module_names) | {"ledgerkit"}
bad = []
for f in pathlib.Path(sys.argv[1]).rglob("*.py"):
    for node in ast.walk(ast.parse(f.read_text())):
        names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                [node.module] if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module else []
        bad += [f"{f.name}: {n}" for n in names if n.split(".")[0] not in allowed]
print("ok    [reference] stdlib-only imports" if not bad else f"FAIL third-party imports: {bad}")
sys.exit(1 if bad else 0)
PY

# patch reproduces reference
cp -r "$ROOT/starter-repo" "$WORK/patched"
(cd "$WORK/patched" && patch -s -p1 < "$ROOT/solution.patch")
if diff -r -x __pycache__ -x .pytest_cache -x '*.egg-info' "$WORK/patched" "$ROOT/reference-solution" >/dev/null; then
  echo "ok    [patch] solution.patch applied to starter == reference-solution"
else
  echo "FAIL  [patch] solution.patch does not reproduce reference-solution"; exit 1
fi
echo "ALL CHECKS PASSED"
