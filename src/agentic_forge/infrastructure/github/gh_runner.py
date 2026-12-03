"""The synchronous seam around gh, from IGhRunner.cs:8-14."""

from collections.abc import Sequence
from typing import Protocol

from agentic_forge.infrastructure.github.gh_result import GhResult


class GhRunner(Protocol):
    """Runs one argument vector without turning a nonzero exit into an exception."""

    def run(self, arguments: Sequence[str]) -> GhResult: ...
