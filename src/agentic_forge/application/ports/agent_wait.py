"""Agent run wait settings, from Ports/AgentWait.cs:5-8."""

from dataclasses import dataclass
from datetime import timedelta


@dataclass(frozen=True)
class AgentWait:
    """How often and how long to look for an agent run."""

    poll_interval: timedelta
    find_attempts: int
    timeout: timedelta
