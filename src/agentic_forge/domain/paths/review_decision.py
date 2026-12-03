"""Review gate decision, from Paths/ReviewDecision.cs:5-8."""

from dataclasses import dataclass

from agentic_forge.domain.workflow.reason import Reason
from agentic_forge.domain.workflow.transition import Transition


@dataclass(frozen=True)
class ReviewDecision:
    """The next transition and files that caused a block."""

    next: Transition
    files: tuple[str, ...]


def blocked(reason: Reason, files: tuple[str, ...]) -> ReviewDecision:
    """Create a review block, as ReviewDecision.cs:7 specifies."""
    return ReviewDecision(Transition.block(reason), files)
