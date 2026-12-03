"""Agent result statuses from Workflow/AgentStatus.cs:5-15."""

from enum import Enum, auto


class AgentStatus(Enum):
    """Status an agent reports in its result, from AgentStatus.cs:5-15."""

    UNKNOWN = auto()
    COMPLETE = auto()
    READY_FOR_REVIEW = auto()
    PASS = auto()
    CHANGES_REQUESTED = auto()
    NEEDS_CLARIFICATION = auto()
    BLOCKED = auto()
