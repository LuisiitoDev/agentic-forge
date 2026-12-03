"""Workflow run facts, from Ports/WorkflowRunInfo.cs:3-8."""

from dataclasses import dataclass


@dataclass(frozen=True)
class WorkflowRunInfo:
    """A workflow run as reported by the engine repository."""

    id: int
    status: str
    conclusion: str | None
    run_started_at: str | None
