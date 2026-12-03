"""Run gh without a shell, following GhProcessRunner.cs:15-65."""

import os
import subprocess
from collections.abc import Sequence

from agentic_forge.infrastructure.github.gh_result import GhResult


class GhProcessRunner:
    """Runs gh with an argv list and captured UTF-8 output, from GhProcessRunner.cs:15-65."""

    def __init__(self, token: str | None = None) -> None:
        self._token = token

    def run(self, arguments: Sequence[str]) -> GhResult:
        if arguments is None:
            raise TypeError("arguments")
        environment = os.environ.copy()
        environment["GH_PROMPT_DISABLED"] = "1"
        if self._token:
            environment["GH_TOKEN"] = self._token
        result = subprocess.run(
            ["gh", *arguments],
            env=environment,
            stdin=None,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        if result is None:
            raise RuntimeError("could not start gh")
        return GhResult(result.returncode, result.stdout, result.stderr)
