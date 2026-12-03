"""A trusted, parsed agent result, from Workflow/TrustedResult.cs:5-7."""

from dataclasses import dataclass

from agentic_forge.domain.workflow.agent_status import AgentStatus
from agentic_forge.domain.workflow.stage import Stage


@dataclass(frozen=True)
class TrustedResult:
    """Stage, creation time, and parsed status, from TrustedResult.cs:5-7."""

    stage: Stage
    created_at: str
    status: AgentStatus
