"""Command-line entry point: python3 -m agentic_forge."""

import sys

from agentic_forge import __version__


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args == ["--version"]:
        print(f"agentic-forge {__version__}")
        return 0
    print("usage: python3 -m agentic_forge --version", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
