"""Command-line entry point: python3 -m agentic_forge."""

from __future__ import annotations

import sys

from agentic_forge import __version__
from agentic_forge.entrypoints.intake import main as intake_main
from agentic_forge.entrypoints.orchestrate import main as orchestrate_main


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args == ["--version"]:
        print(f"agentic-forge {__version__}")
        return 0
    if args and args[0] == "intake":
        return intake_main(args[1:])
    if args and args[0] == "orchestrate":
        return orchestrate_main(args[1:])
    print("usage: python3 -m agentic_forge --version | intake | orchestrate", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
