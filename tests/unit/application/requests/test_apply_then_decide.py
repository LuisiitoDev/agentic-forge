"""Translation of ApplyThenDecideTests.cs:1-47."""

from datetime import timedelta

from fakes.fake_github_reader import FakeGitHubReader
from fakes.fake_result_reader import FakeResultReader
from fakes.fake_workflow_runs_for_agent_run import FakeWorkflowRunsForAgentRun
from fakes.recording_agent_dispatcher import RecordingAgentDispatcher
from fakes.recording_github_writer import RecordingGitHubWriter

from agentic_forge.application.ports.agent_run_outcome import AgentRunOutcome
from agentic_forge.application.ports.agent_run_status import AgentRunStatus
from agentic_forge.application.ports.agent_wait import AgentWait
from agentic_forge.application.ports.issue_comment import IssueComment
from agentic_forge.application.ports.request_ref import RequestRef
from agentic_forge.application.ports.workflow_run_info import WorkflowRunInfo
from agentic_forge.application.requests.apply_kind import ApplyKind
from agentic_forge.application.requests.apply_transition import ApplyTransition
from agentic_forge.application.requests.decide_after_agent_run import DecideAfterAgentRun
from agentic_forge.domain.workflow.outcome import Outcome
from agentic_forge.domain.workflow.stage import Stage
from agentic_forge.domain.workflow.stage_rules import start_request


def test_apply_outcome_run_id_feeds_decision_that_follows() -> None:
    log: list[str] = []
    github = FakeGitHubReader()
    github.labels.add("forge")
    github.comments[12] = [
        IssueComment("forge[bot]", "2026-12-01T09:05:00Z", "## BA result: complete\n\n```json\n{}\n```\n")
    ]
    dispatcher = RecordingAgentDispatcher(log)
    dispatcher.outcome = AgentRunOutcome(AgentRunStatus.COMPLETED, "success", None, 77)
    runs = FakeWorkflowRunsForAgentRun()
    runs.runs[77] = WorkflowRunInfo(77, "completed", "success", "2026-12-01T09:00:00Z")
    wait = AgentWait(timedelta(seconds=20), 9, timedelta(seconds=5400))
    applied = ApplyTransition(github, RecordingGitHubWriter(github, log), dispatcher, "forge[bot]").execute(
        RequestRef("o/r", 12), start_request(True, frozenset()), wait
    )
    decision = DecideAfterAgentRun(github, runs, FakeResultReader(), "forge[bot]").execute(
        RequestRef("o/r", 12),
        Stage.BA,
        applied.run.run_id,  # type: ignore[union-attr]
    )
    assert applied.kind is ApplyKind.DISPATCHED and applied.run is not None and applied.run.run_id == 77
    assert decision.transition.outcome is Outcome.DISPATCH and decision.transition.dispatch is Stage.PLANNER
