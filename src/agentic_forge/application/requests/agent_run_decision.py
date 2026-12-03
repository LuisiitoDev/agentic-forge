"""Decision after an agent run, from Requests/AgentRunDecision.cs:5-12."""

from dataclasses import dataclass

from agentic_forge.domain.workflow.agent_run import AgentRun
from agentic_forge.domain.workflow.stage import Stage
from agentic_forge.domain.workflow.transition import Transition


@dataclass(frozen=True)
class AgentRunDecision:
    """Transition and run facts, per AgentRunDecision.cs:12."""

    stage: Stage
    transition: Transition
    facts: AgentRun
