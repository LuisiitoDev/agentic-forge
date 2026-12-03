"""Ordered stage result rule record from Workflow/RunRule.cs:7-13."""

from collections.abc import Callable
from dataclasses import dataclass

from agentic_forge.domain.workflow.agent_run import AgentRun
from agentic_forge.domain.workflow.agent_status import AgentStatus
from agentic_forge.domain.workflow.stage import Stage
from agentic_forge.domain.workflow.transition import Transition


@dataclass(frozen=True)
class RunRule:
    """A status and optional stage matcher with its decision, from RunRule.cs:7-13."""

    on_stage: Stage | None
    on_status: AgentStatus
    decide: Callable[[AgentRun], Transition]

    def matches(self, stage: Stage, status: AgentStatus) -> bool:
        """Match status and optional stage, as RunRule.cs:11-12 specifies."""
        return status is self.on_status and (self.on_stage is None or self.on_stage is stage)
