"""The intake decision use case, from DecideIntake.cs:13-34."""

from agentic_forge.application.intake.intake_answer import IntakeAnswer
from agentic_forge.application.intake.intake_dispatch import IntakeDispatch
from agentic_forge.application.intake.intake_event import IntakeEvent
from agentic_forge.domain.intake import IntakeInput, IntakeOutcome, decide, text


def execute(event: IntakeEvent) -> IntakeAnswer:
    """Map application facts through the domain rules, from DecideIntake.cs:17-34."""
    decision = decide(
        IntakeInput(
            event.event_name,
            event.action,
            event.repo,
            event.sender,
            event.sender_type,
            event.issue,
            event.is_pull_request,
            event.label,
            event.issue_labels,
            event.bot_login,
            event.delivery,
        )
    )
    if decision.outcome is IntakeOutcome.DISPATCH and decision.payload is not None:
        p = decision.payload
        return IntakeAnswer(IntakeDispatch(p.event, p.action, p.target, p.issue, p.sender, p.delivery, p.label), "")
    return IntakeAnswer(None, text(decision.reason))
