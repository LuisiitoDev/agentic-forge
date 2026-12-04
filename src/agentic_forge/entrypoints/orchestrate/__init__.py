"""`python -m agentic_forge orchestrate`: the port of .github/forge/orchestrate.cs (ADR-0049)."""

from __future__ import annotations

import sys
from collections.abc import Sequence

from agentic_forge.entrypoints.orchestrate.orchestrator import run
from agentic_forge.entrypoints.orchestrate.test_hook import serve


def main(args: Sequence[str]) -> int:
    """No argument runs the orchestration (`return Orchestrator.Run()`, orchestrate.cs:58); `--test` serves the test
    hook (orchestrate.cs:53-56). Anything else is a usage error."""
    if list(args) == []:
        return run()
    if list(args) == ["--test"]:
        return serve()
    print("usage: python3 -m agentic_forge orchestrate [--test]", file=sys.stderr)
    return 2
