"""Human event decision result, from Requests/HumanEventOutcome.cs:9-42."""

from dataclasses import dataclass

from agentic_forge.application.requests.human_event_verdict import HumanEventVerdict
from agentic_forge.domain.workflow.human_route import HumanRoute
from agentic_forge.domain.workflow.outcome import Outcome
from agentic_forge.domain.workflow.reason import Reason
from agentic_forge.domain.workflow.transition import Transition


@dataclass(frozen=True)
class HumanEventOutcome:
    """Outcome of a human event decision, per HumanEventOutcome.cs:15-31."""

    verdict: HumanEventVerdict
    route: HumanRoute = HumanRoute.IGNORED
    ignored_reason: Reason = Reason.NONE
    consumed_label: str | None = None
    next: Transition | None = None

    @property
    def is_ignored(self) -> bool:
        """Whether the verdict is ignored, per HumanEventOutcome.cs:31."""
        return self.verdict is HumanEventVerdict.IGNORED


def ignored(route: HumanRoute, reason: Reason, consumed: str | None = None) -> HumanEventOutcome:
    """Create an ignored result, per HumanEventOutcome.cs:33-34."""
    return HumanEventOutcome(HumanEventVerdict.IGNORED, route, reason, consumed)


def other_route(route: HumanRoute, consumed: str | None) -> HumanEventOutcome:
    """Create a route handled by another use case, per HumanEventOutcome.cs:36-37."""
    return HumanEventOutcome(HumanEventVerdict.OTHER_ROUTE, route, consumed_label=consumed)


def from_transition(route: HumanRoute, consumed: str | None, transition: Transition) -> HumanEventOutcome:
    """Map a gate and transition result, per HumanEventOutcome.cs:39-42."""
    if transition.outcome is Outcome.IGNORED:
        return ignored(route, transition.reason, consumed)
    return HumanEventOutcome(HumanEventVerdict.DECIDED, route, consumed_label=consumed, next=transition)
