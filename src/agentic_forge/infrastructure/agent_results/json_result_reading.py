"""Outcome returned by the JSON comment reader."""

from dataclasses import dataclass

from agentic_forge.domain.contracts.validation import ContractErrorView


@dataclass(frozen=True)
class JsonResultReading:
    payload: str | None
    agent: str | None
    status: str | None
    errors: tuple[ContractErrorView, ...]

    @property
    def is_valid(self) -> bool:
        return not self.errors

    @staticmethod
    def accepted(payload: str, agent: str, status: str) -> "JsonResultReading":
        return JsonResultReading(payload, agent, status, ())

    @staticmethod
    def refused(errors: tuple[ContractErrorView, ...]) -> "JsonResultReading":
        return JsonResultReading(None, None, None, errors)

    @staticmethod
    def refusal(location: str, code: str, message: str) -> "JsonResultReading":
        return JsonResultReading.refused((ContractErrorView(location, code, message),))
