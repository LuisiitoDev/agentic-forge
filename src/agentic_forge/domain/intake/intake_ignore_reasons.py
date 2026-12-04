"""Stable ignore reason text, from intake.cs:56-85."""

from agentic_forge.domain.intake.intake_ignore_reason import IntakeIgnoreReason

_TEXT = {
    IntakeIgnoreReason.NONE: "",
    IntakeIgnoreReason.EVENT_NOT_HANDLED: "event not handled",
    IntakeIgnoreReason.SENDER_IS_BOT: "sender is a bot",
    IntakeIgnoreReason.MALFORMED_TARGET: "malformed target",
    IntakeIgnoreReason.MALFORMED_SENDER: "malformed sender",
    IntakeIgnoreReason.MALFORMED_ISSUE_NUMBER: "malformed issue number",
    IntakeIgnoreReason.PULL_REQUEST: "pull request",
    IntakeIgnoreReason.LABEL_NOT_HANDLED: "label not handled",
    IntakeIgnoreReason.LABEL_NOT_ON_A_REQUEST: "label is not on a request",
}


def text(reason: IntakeIgnoreReason) -> str:
    """Return the fixed text for a reason, from intake.cs:56-85."""
    return _TEXT[reason]
