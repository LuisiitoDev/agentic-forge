"""GitHub issue event data, from Ports/IssueEvent.cs:3-8."""

from dataclasses import dataclass


@dataclass(frozen=True)
class IssueEvent:
    """One untrusted entry from an issue event log."""

    kind: str
    label: str | None
    actor: str | None
