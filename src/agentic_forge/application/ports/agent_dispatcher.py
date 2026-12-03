"""Port for dispatching an agent and waiting for its run, from IAgentDispatcher.cs:9-12."""

from typing import Protocol

from agentic_forge.application.ports.agent_dispatch import AgentDispatch
from agentic_forge.application.ports.agent_run_outcome import AgentRunOutcome
from agentic_forge.application.ports.agent_wait import AgentWait


class AgentDispatcher(Protocol):
    """Starts an agent run and waits; start failures propagate."""

    def dispatch_and_await(self, dispatch: AgentDispatch, wait: AgentWait) -> AgentRunOutcome: ...
