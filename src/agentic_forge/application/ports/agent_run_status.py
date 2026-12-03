"""Agent run wait statuses, from Ports/AgentRunStatus.cs:3-14."""

from enum import Enum, auto


class AgentRunStatus(Enum):
    """How the wait for an agent run ended."""

    COMPLETED = auto()
    NOT_STARTED = auto()
    TIMED_OUT = auto()
