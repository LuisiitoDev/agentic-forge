"""Workflow transitions from Workflow/Transition.cs:7-65."""

from dataclasses import dataclass, field

from agentic_forge.domain.workflow.outcome import Outcome
from agentic_forge.domain.workflow.reason import Reason
from agentic_forge.domain.workflow.result_thread import ResultThread
from agentic_forge.domain.workflow.stage import Stage
from agentic_forge.domain.workflow.state_effect import StateEffect
from agentic_forge.domain.workflow.state_label import StateLabel


@dataclass(frozen=True)
class Transition:
    """Decision to apply, with the same defaults as Transition.cs:9-25."""

    outcome: Outcome
    reason: Reason = Reason.NONE
    dispatch: Stage | None = None
    thread: ResultThread = ResultThread.ISSUE
    state: StateEffect = field(default_factory=StateEffect.keep)
    remove_ready_for_dev: bool = False
    post_clarification_questions: bool = False
    ensure_labels: bool = False

    @classmethod
    def ignore(cls, reason: Reason) -> "Transition":
        """Create an ignored transition, as Transition.cs:37 specifies."""
        return cls(Outcome.IGNORED, reason=reason)

    @classmethod
    def block(cls, reason: Reason) -> "Transition":
        """Create a blocked transition, as Transition.cs:39-44 specifies."""
        return cls(Outcome.BLOCKED, reason=reason, state=StateEffect.set_(StateLabel.BLOCKED))

    @classmethod
    def hold(cls, state: StateEffect, remove_ready_for_dev: bool = False) -> "Transition":
        """Create a hold transition, as Transition.cs:46-52 specifies."""
        return cls(Outcome.HOLD, state=state, remove_ready_for_dev=remove_ready_for_dev)

    @classmethod
    def send(
        cls, stage: Stage, thread: ResultThread, state: StateEffect, remove_ready_for_dev: bool = False
    ) -> "Transition":
        """Create a dispatch transition, as Transition.cs:54-64 specifies."""
        return cls(
            Outcome.DISPATCH,
            dispatch=stage,
            thread=thread,
            state=state,
            remove_ready_for_dev=remove_ready_for_dev,
        )
