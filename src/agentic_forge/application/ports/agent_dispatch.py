"""Agent dispatch request, from Ports/AgentDispatch.cs:3-14."""

from dataclasses import dataclass

from agentic_forge.application.ports.request_ref import RequestRef


@dataclass(frozen=True)
class AgentDispatch:
    """One agent run to start for a request, as AgentDispatch.cs:14 specifies."""

    agent: str
    request: RequestRef
    thread: int
    pull_request: int | None = None
    branch: str | None = None
