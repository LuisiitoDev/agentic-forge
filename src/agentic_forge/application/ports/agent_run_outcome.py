"""Result of waiting for an agent run, from Ports/AgentRunOutcome.cs:5-10."""

from dataclasses import dataclass
from datetime import datetime

from agentic_forge.application.ports.agent_run_status import AgentRunStatus


@dataclass(frozen=True)
class AgentRunOutcome:
    """What awaiting a dispatched agent run produced."""

    status: AgentRunStatus
    conclusion: str
    started_at: datetime | None
    run_id: int | None
