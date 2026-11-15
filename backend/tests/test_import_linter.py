"""Import-linter contracts pass (module boundaries enforced).

Run in-process (click CliRunner) instead of a subprocess to avoid console-script
pipe inheritance and to keep the test fast.
"""

from __future__ import annotations

import contextlib
import os
from pathlib import Path

from click.testing import CliRunner
from importlinter.cli import lint_imports_command


@contextlib.contextmanager
def _chdir(path: Path):
    old = Path.cwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(old)


def test_import_linter_passes():
    repo = Path(__file__).resolve().parents[1]
    runner = CliRunner()
    with _chdir(repo):
        result = runner.invoke(lint_imports_command, [])
    assert result.exit_code == 0, result.output
    assert "0 broken" in result.output
