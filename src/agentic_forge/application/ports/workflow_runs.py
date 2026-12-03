"""Workflow run reader port, from IWorkflowRuns.cs:10-14."""

from typing import Protocol

from agentic_forge.application.ports.workflow_run_info import WorkflowRunInfo


class WorkflowRuns(Protocol):
    """Reads an existing engine workflow run."""

    def get_run(self, run_id: int) -> WorkflowRunInfo | None: ...
