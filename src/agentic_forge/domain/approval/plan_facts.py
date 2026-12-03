"""Planner result facts from Approval/PlanFacts.cs:5-8."""

from dataclasses import dataclass

from agentic_forge.domain.workflow.agent_status import AgentStatus


@dataclass(frozen=True)
class PlanFacts:
    """Facts read from a Planner result; null paths mean they were unreadable."""

    status: AgentStatus
    app_tasks: str
    infra_tasks: str
    declared_paths: tuple[str, ...] | None
