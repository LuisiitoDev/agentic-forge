"""Dispatcher recorder following Requests/RecordingAgentDispatcher.cs:13-33."""

from datetime import UTC, datetime

from agentic_forge.application.ports.agent_dispatch import AgentDispatch
from agentic_forge.application.ports.agent_run_outcome import AgentRunOutcome
from agentic_forge.application.ports.agent_run_status import AgentRunStatus
from agentic_forge.application.ports.agent_wait import AgentWait
from fakes.recording_github_writer import WriteFailure


class RecordingAgentDispatcher:
    def __init__(self, log: list[str]) -> None:
        self.log = log
        self.dispatches: list[AgentDispatch] = []
        self.outcome = AgentRunOutcome(
            status=AgentRunStatus.COMPLETED,
            conclusion="success",
            started_at=datetime(2026, 12, 1, 10, tzinfo=UTC),
            run_id=5,
        )
        self.throws = False

    def dispatch_and_await(self, dispatch: AgentDispatch, wait: AgentWait) -> AgentRunOutcome:
        if self.throws:
            self.log.append(f"failed:dispatch:{dispatch.agent}")
            raise WriteFailure("dispatch failed")
        self.log.append(f"dispatch:{dispatch.agent}")
        self.dispatches.append(dispatch)
        return self.outcome
