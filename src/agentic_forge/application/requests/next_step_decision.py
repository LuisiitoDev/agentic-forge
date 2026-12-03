"""Retry decision and facts, from Requests/NextStepDecision.cs:5-11."""

from dataclasses import dataclass

from agentic_forge.domain.workflow.retry_facts import RetryFacts
from agentic_forge.domain.workflow.transition import Transition


@dataclass(frozen=True)
class NextStepDecision:
    """Transition and request facts, per NextStepDecision.cs:9-11."""

    transition: Transition
    facts: RetryFacts
