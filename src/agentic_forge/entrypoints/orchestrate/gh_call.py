"""Running `gh`: `Orchestrator.Gh`, orchestrate.cs:332-350, with the process call injectable."""

from __future__ import annotations

import os
import shutil
import subprocess
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

from agentic_forge.domain.text import dotnet_trim
from agentic_forge.entrypoints.orchestrate.dotnet_errors import Win32Exception
from agentic_forge.entrypoints.orchestrate.forge_error import ForgeError


@dataclass(frozen=True, slots=True)
class ProcessResult:
    """What a finished `gh` process left: its exit code and its decoded output streams."""

    exit_code: int
    stdout: str
    stderr: str


ProcessCall = Callable[[Sequence[str], Mapping[str, str]], ProcessResult]

_BOM = "\ufeff"


def _decode(data: bytes) -> str:
    """`StandardOutputEncoding = UTF8`: a StreamReader drops a leading byte order mark; bad bytes become U+FFFD.
    No newline translation, unlike Python's text mode."""
    text = data.decode("utf-8", errors="replace")
    return text[1:] if text.startswith(_BOM) else text


def start_process(argv: Sequence[str], env: Mapping[str, str]) -> ProcessResult:
    """`Process.Start` of orchestrate.cs:334-346: `gh` is found on the PATH of this process; the child gets exactly
    `env`; stdin is not redirected; both streams are UTF-8. A missing or unrunnable `gh` is a Win32Exception."""
    executable = shutil.which(argv[0], path=os.environ.get("PATH"))
    if executable is None:
        raise Win32Exception(
            f"An error occurred trying to start process '{argv[0]}' with working directory '{os.getcwd()}'. "
            "No such file or directory"
        )
    try:
        completed = subprocess.run(
            [executable, *argv[1:]],
            env=dict(env),
            stdin=None,
            capture_output=True,
            check=False,
        )
    except OSError as error:
        raise Win32Exception(
            f"An error occurred trying to start process '{argv[0]}' with working directory '{os.getcwd()}'. "
            f"{error.strerror}"
        ) from error
    code = completed.returncode
    return ProcessResult(128 - code if code < 0 else code, _decode(completed.stdout), _decode(completed.stderr))


class GhCall:
    """`Gh(token, args, check)`: the environment of the child is this orchestrator's environment plus `GH_TOKEN`."""

    def __init__(self, env: Mapping[str, str], process: ProcessCall | None = None) -> None:
        self._env = env
        self._process = start_process if process is None else process

    def __call__(self, token: str, args: Sequence[str], check: bool = True) -> str:
        """orchestrate.cs:332-350. Stdout when the exit code is 0, else ""; a non-zero exit with `check` is a
        ForgeError carrying the first two arguments and the trimmed stderr."""
        child_env = dict(self._env)
        child_env["GH_TOKEN"] = token
        result = self._process(["gh", *args], child_env)
        if result.exit_code != 0 and check:
            raise ForgeError(f"gh {' '.join(args[:2])} failed ({result.exit_code}): {dotnet_trim(result.stderr)}")
        return result.stdout if result.exit_code == 0 else ""
