"""Parsing for agent status text, from Workflow/AgentStatuses.cs:5-20."""

from agentic_forge.domain.workflow.agent_status import AgentStatus


def parse(text: str | None) -> AgentStatus:
    """Parse only the six exact status strings, as AgentStatuses.cs:8-20 specifies."""
    if text is None:
        return AgentStatus.UNKNOWN
    return {
        "complete": AgentStatus.COMPLETE,
        "ready-for-review": AgentStatus.READY_FOR_REVIEW,
        "pass": AgentStatus.PASS,
        "changes-requested": AgentStatus.CHANGES_REQUESTED,
        "needs-clarification": AgentStatus.NEEDS_CLARIFICATION,
        "blocked": AgentStatus.BLOCKED,
    }.get(text, AgentStatus.UNKNOWN)
