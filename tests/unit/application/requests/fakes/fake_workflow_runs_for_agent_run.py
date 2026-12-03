"""Workflow run fake mirroring Requests/FakeWorkflowRunsForAgentRun.cs:9-15."""

from agentic_forge.application.ports.workflow_run_info import WorkflowRunInfo


class FakeWorkflowRunsForAgentRun:
    """Look up configured workflow runs by id."""

    def __init__(self) -> None:
        self.runs: dict[int, WorkflowRunInfo] = {}

    def get_run(self, run_id: int) -> WorkflowRunInfo | None:
        return self.runs.get(run_id)
