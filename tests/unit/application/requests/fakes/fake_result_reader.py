"""Result reader fake mirroring Requests/FakeResultReader.cs:14-43."""

import re

from agentic_forge.application.ports.agent_result_reading import AgentResultReading
from agentic_forge.application.ports.plan_summary import PlanSummary
from agentic_forge.application.ports.result_refusal import ResultRefusal

_HEADING = re.compile(r"^## (BA|Planner|Coder|Reviewer) result: ([a-z-]+)")


class FakeResultReader:
    """Reads test result headings, supports malformed blocks and records reads."""

    def __init__(self) -> None:
        self.reads: list[str] = []
        self.agent_override: str | None = None
        self.plan = PlanSummary(["src/app/"], "1", "0")
        self.plans_by_body: dict[str, PlanSummary] = {}

    def read(self, comment: str | None) -> AgentResultReading:
        body = comment or ""
        self.reads.append(body)
        match = _HEADING.match(body)
        if match is None or "MALFORMED" in body:
            return AgentResultReading.refused((ResultRefusal("$", "malformed", "not a valid result"),))
        agent = match.group(1).lower()
        plan = self.plans_by_body.get(body, self.plan) if agent == "planner" else None
        return AgentResultReading.accepted(
            "{}", agent if self.agent_override is None else self.agent_override, match.group(2), plan
        )
