"""Apply plausible-but-wrong changes to the reference solution and confirm the
hidden suite rejects each one. Run from benchmark-task/: python scripts/mutation_check.py"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REF = ROOT / "reference-solution"
HIDDEN = ROOT / "hidden-tests"

# (name, file, old, new)
MUTANTS = [
    ("float amounts", "parser.py", 'value = Decimal(m.group("int")', 'value = float(m.group("int")'),
    ("add first occurrences, not last", "importer.py", "for txn in txns[m:] if m < n", "for txn in txns[:n - m] if m < n"),
    ("dedup ignores repeats in file", "importer.py", "n, m = len(txns), stored_prints.get(fp, 0)", "n, m = 1, stored_prints.get(fp, 0)"),
    ("id rows match fingerprints", "importer.py", "for t in existing if t.external_id is None)", "for t in existing)"),
    ("no in-file duplicate id check", "importer.py", "if key in seen_ids:", "if False:"),
    ("no rollback on save failure", "importer.py", "        store.replace_all(existing)\n", ""),
    ("non-atomic save", "store.py", "            os.replace(tmp_name, self.path)", "            self.path.write_text(text)"),
    ("temp file leaked on failure", "store.py", "                os.unlink(tmp_name)", "                pass"),
    ("date before currency precedence swapped", "parser.py",
     "    when = parse_date(values[\"date\"])\n    currency = parse_currency(values[\"currency\"])",
     "    currency = parse_currency(values[\"currency\"])\n    when = parse_date(values[\"date\"])"),
    ("lenient thousands separators", "parser.py", r'(?:,\d{3})+', r'(?:,\d+)+'),
    ("trailing zeros allowed", "parser.py", "if len(frac) > MINOR_UNITS[currency]:", "if len(frac.rstrip('0')) > MINOR_UNITS[currency]:"),
    ("negative zero kept", "currencies.py", "        value = abs(value)", "        pass"),
    ("mixed currency silently summed", "reports.py", "        if account in currency_of:", "        if False:"),
    ("legacy floats not via str", "store.py", "Decimal(str(raw)) if legacy", "Decimal(raw) if legacy"),
    ("future version accepted", "store.py", "version > FORMAT_VERSION or ", ""),
    ("blank lines not counted", "parser.py", "            start = prev_line + 1\n", "            start = prev_line\n"),
    ("errors unsorted / strict partial", "importer.py", "    if strict and errors:\n        raise ImportValidationError(errors)\n", ""),
    ("cli exit 0 on rejects", "cli.py", "return 2 if report.rejected else 0", "return 0"),
    ("float coercion via float repr", "models.py", "value = Decimal(str(value))", "value = Decimal(value)"),
    ("bool accepted", "models.py", "isinstance(value, bool) or ", ""),
]


def run(tree: Path) -> bool:
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", str(HIDDEN)],
        env={"PYTHONPATH": str(tree), "PATH": "/usr/bin:/bin"},
        capture_output=True, text=True,
    )
    return proc.returncode == 0


def main() -> int:
    survivors = []
    for name, rel, old, new in MUTANTS:
        with tempfile.TemporaryDirectory() as tmp:
            tree = Path(tmp) / "repo"
            shutil.copytree(REF, tree, ignore=shutil.ignore_patterns("__pycache__"))
            target = tree / "ledgerkit" / rel
            src = target.read_text()
            if old not in src:
                print(f"[SETUP ERROR] {name}: pattern not found")
                survivors.append(name)
                continue
            target.write_text(src.replace(old, new, 1))
            passed = run(tree)
            print(f"[{'SURVIVED' if passed else 'killed  '}] {name}")
            if passed:
                survivors.append(name)
    print(f"\n{len(MUTANTS) - len(survivors)}/{len(MUTANTS)} mutants handled; survivors: {survivors or 'none'}")
    return 1 if survivors else 0


if __name__ == "__main__":
    raise SystemExit(main())
