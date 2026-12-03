"""Human-event decision values from Workflow/HumanDecision.cs:7."""

from dataclasses import dataclass

from agentic_forge.domain.workflow.human_route import HumanRoute
from agentic_forge.domain.workflow.reason import Reason


@dataclass(frozen=True)
class HumanDecision:
    """Route, reason, and consumed signal label, from HumanDecision.cs:7."""

    route: HumanRoute
    reason: Reason
    consumed_label: str | None
