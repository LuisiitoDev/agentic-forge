"""Pure intake decision rules, ported from .github/forge/intake.cs:50-92."""

from __future__ import annotations

import re

from agentic_forge.domain.intake.dispatch_payload import DispatchPayload
from agentic_forge.domain.intake.intake_decision import IntakeDecision
from agentic_forge.domain.intake.intake_ignore_reason import IntakeIgnoreReason
from agentic_forge.domain.intake.intake_input import IntakeInput
from agentic_forge.domain.text import invariant_lower

_REPO = re.compile(r"[A-Za-z0-9._-]+/[A-Za-z0-9._-]+", re.ASCII)
_LOGIN = re.compile(r"[A-Za-z0-9-]+(?:\[bot\])?", re.ASCII)
_ISSUE = re.compile(r"[1-9][0-9]*", re.ASCII)
_LABELS = ("forge", "ready-for-dev", "clarified", "retry")
_ON_REQUEST = ("clarified", "retry")


def decide(input: IntakeInput | None) -> IntakeDecision:
    """Apply intake.cs:50-92 checks in order; all patterns match the complete input."""
    if input is None:
        return IntakeDecision.ignore(IntakeIgnoreReason.EVENT_NOT_HANDLED)
    if input.event_name != "issues" or input.action != "labeled":
        return IntakeDecision.ignore(IntakeIgnoreReason.EVENT_NOT_HANDLED)
    sender = invariant_lower(input.sender)
    bot = invariant_lower(input.bot_login)
    if input.sender_type == "Bot" or sender.endswith("[bot]") or (bool(bot) and sender == bot):
        return IntakeDecision.ignore(IntakeIgnoreReason.SENDER_IS_BOT)
    if _REPO.fullmatch(input.repo) is None:
        return IntakeDecision.ignore(IntakeIgnoreReason.MALFORMED_TARGET)
    if _LOGIN.fullmatch(input.sender) is None:
        return IntakeDecision.ignore(IntakeIgnoreReason.MALFORMED_SENDER)
    if _ISSUE.fullmatch(input.issue) is None:
        return IntakeDecision.ignore(IntakeIgnoreReason.MALFORMED_ISSUE_NUMBER)
    if input.is_pull_request:
        return IntakeDecision.ignore(IntakeIgnoreReason.PULL_REQUEST)
    if input.label not in _LABELS:
        return IntakeDecision.ignore(IntakeIgnoreReason.LABEL_NOT_HANDLED)
    if input.label in _ON_REQUEST and "forge" not in input.issue_labels:
        return IntakeDecision.ignore(IntakeIgnoreReason.LABEL_NOT_ON_A_REQUEST)
    issue = int(input.issue)
    if issue > 9223372036854775807:
        return IntakeDecision.ignore(IntakeIgnoreReason.MALFORMED_ISSUE_NUMBER)
    return IntakeDecision.dispatch(
        DispatchPayload(input.event_name, input.action, input.repo, issue, input.sender, input.delivery, input.label)
    )
