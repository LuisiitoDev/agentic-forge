"""A dispatch payload or fixed ignore reason, from IntakeDecision.cs:3-36."""

from __future__ import annotations

from dataclasses import dataclass

from agentic_forge.domain.intake.dispatch_payload import DispatchPayload
from agentic_forge.domain.intake.intake_ignore_reason import IntakeIgnoreReason
from agentic_forge.domain.intake.intake_outcome import IntakeOutcome


@dataclass(frozen=True)
class IntakeDecision:
    """The result of the pure intake decision."""

    outcome: IntakeOutcome
    reason: IntakeIgnoreReason
    payload: DispatchPayload | None

    @staticmethod
    def dispatch(payload: DispatchPayload) -> IntakeDecision:
        """Create a dispatch decision, from IntakeDecision.cs:24."""
        return IntakeDecision(IntakeOutcome.DISPATCH, IntakeIgnoreReason.NONE, payload)

    @staticmethod
    def ignore(reason: IntakeIgnoreReason) -> IntakeDecision:
        """Create an ignore decision, from IntakeDecision.cs:27."""
        return IntakeDecision(IntakeOutcome.IGNORE, reason, None)
