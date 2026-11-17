import textwrap
from pathlib import Path

import pytest

HEADER = "account,date,amount,currency,description,id"


@pytest.fixture
def write_csv(tmp_path: Path):
    """Write CSV text (dedented, leading newline stripped) and return its path."""
    counter = {"n": 0}

    def _write(content: str, name: str | None = None, *, raw: bool = False) -> Path:
        counter["n"] += 1
        path = tmp_path / (name or f"stmt{counter['n']}.csv")
        text = content if raw else textwrap.dedent(content).lstrip("\n")
        path.write_text(text, encoding="utf-8")
        return path

    return _write


@pytest.fixture
def store_path(tmp_path: Path) -> Path:
    return tmp_path / "ledger.json"
