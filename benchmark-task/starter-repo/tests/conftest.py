import textwrap
from pathlib import Path

import pytest


@pytest.fixture
def write_csv(tmp_path: Path):
    def _write(content: str, name: str = "statement.csv") -> Path:
        path = tmp_path / name
        path.write_text(textwrap.dedent(content).lstrip(), encoding="utf-8")
        return path

    return _write
