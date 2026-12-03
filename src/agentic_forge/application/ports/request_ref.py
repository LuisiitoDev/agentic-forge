"""A request identity, from Ports/RequestRef.cs:3-4."""

from dataclasses import dataclass


@dataclass(frozen=True)
class RequestRef:
    """Names a target repository and issue."""

    repository: str
    issue: int
