"""Validated result or refusal returned by an agent result reader."""

from dataclasses import dataclass

from agentic_forge.application.ports.plan_summary import PlanSummary
from agentic_forge.application.ports.result_refusal import ResultRefusal


@dataclass(frozen=True)
class AgentResultReading:
    payload: str | None
    agent: str | None
    status: str | None
    plan: PlanSummary | None
    refusals: tuple[ResultRefusal, ...]

    @property
    def is_valid(self) -> bool:
        return not self.refusals

    @staticmethod
    def accepted(payload: str, agent: str, status: str, plan: PlanSummary | None = None) -> "AgentResultReading":
        return AgentResultReading(payload, agent, status, plan, ())

    @staticmethod
    def refused(refusals: tuple[ResultRefusal, ...]) -> "AgentResultReading":
        return AgentResultReading(None, None, None, None, refusals)
