"""Intake decision contracts and rules, ported from .github/forge/intake.cs:50-92."""

from agentic_forge.domain.intake.dispatch_payload import DispatchPayload
from agentic_forge.domain.intake.intake_decision import IntakeDecision
from agentic_forge.domain.intake.intake_ignore_reason import IntakeIgnoreReason
from agentic_forge.domain.intake.intake_ignore_reasons import text
from agentic_forge.domain.intake.intake_input import IntakeInput
from agentic_forge.domain.intake.intake_outcome import IntakeOutcome
from agentic_forge.domain.intake.intake_rules import decide

__all__ = ["DispatchPayload", "IntakeDecision", "IntakeIgnoreReason", "IntakeInput", "IntakeOutcome", "decide", "text"]
