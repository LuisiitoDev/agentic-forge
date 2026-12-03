"""Typed facade for the untyped contract validator."""

from dataclasses import dataclass

from agentic_forge.domain.contracts import contract


@dataclass(frozen=True)
class ContractErrorView:
    location: str
    code: str
    message: str


def validate_agent_result(payload: str) -> list[ContractErrorView]:
    """Validate an AgentResult payload, exposing typed contract errors."""
    errors = contract.agent_result_v1().validate(payload)  # type: ignore[no-untyped-call]
    return [ContractErrorView(error.location, error.code, error.message) for error in errors]
