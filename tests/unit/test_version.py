"""Tests of the python3 -m agentic_forge entry point."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from agentic_forge.__main__ import main

SRC = Path(__file__).resolve().parents[2] / "src"


def _run_module(*args: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "PYTHONPATH": str(SRC)}
    return subprocess.run(
        [sys.executable, "-m", "agentic_forge", *args],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_version_flag_prints_the_version_and_exits_zero() -> None:
    result = _run_module("--version")
    assert result.returncode == 0
    assert result.stdout == "agentic-forge 0.1.0\n"


def test_no_arguments_exits_with_usage_error() -> None:
    result = _run_module()
    assert result.returncode == 2
    assert "usage: python3 -m agentic_forge --version" in result.stderr


def test_main_prints_the_version(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--version"]) == 0
    assert capsys.readouterr().out == "agentic-forge 0.1.0\n"
