"""Human label event gate from Workflow/HumanEventGate.cs:7-42."""

from agentic_forge.domain.approval.human_writer import is_authorised
from agentic_forge.domain.approval.writer_facts import WriterFacts
from agentic_forge.domain.workflow.human_decision import HumanDecision
from agentic_forge.domain.workflow.human_route import HumanRoute
from agentic_forge.domain.workflow.reason import Reason


def evaluate(event_action: str, label: str, label_confirmed: bool, sender: WriterFacts) -> HumanDecision:
    """Route confirmed writer label events in order, as HumanEventGate.cs:15-41 specifies."""
    if event_action != "issues/labeled" or label not in ("forge", "ready-for-dev", "clarified", "retry"):
        return HumanDecision(HumanRoute.IGNORED, Reason.NOT_A_HUMAN_EVENT, None)
    if not label_confirmed:
        return HumanDecision(HumanRoute.IGNORED, Reason.LABEL_NOT_CONFIRMED, None)
    if not is_authorised(sender):
        return HumanDecision(HumanRoute.IGNORED, Reason.SENDER_NOT_AUTHORISED, None)
    routes = {
        "forge": (HumanRoute.START_REQUEST, None),
        "ready-for-dev": (HumanRoute.APPROVE, None),
        "clarified": (HumanRoute.RESUME, "clarified"),
        "retry": (HumanRoute.RETRY, "retry"),
    }
    route, consumed = routes[label]
    return HumanDecision(route, Reason.NONE, consumed)
