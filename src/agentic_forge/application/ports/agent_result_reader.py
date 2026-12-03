"""Application port for reading and validating result comments."""

from typing import Protocol

from agentic_forge.application.ports.agent_result_reading import AgentResultReading


class AgentResultReader(Protocol):
    def read(self, comment: str | None) -> AgentResultReading: ...
