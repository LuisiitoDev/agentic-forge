"""Review start result, from Requests/ReviewStartOutcome.cs:9-57."""

from dataclasses import dataclass

from agentic_forge.application.requests.plan_binding_refusal import PlanBindingRefusal
from agentic_forge.application.requests.review_start_verdict import ReviewStartVerdict
from agentic_forge.domain.paths.review_decision import ReviewDecision
from agentic_forge.domain.paths.review_facts import ReviewFacts
from agentic_forge.domain.workflow.reason import Reason
from agentic_forge.domain.workflow.transition import Transition


@dataclass(frozen=True)
class ReviewStartOutcome:
    """What the read-only review start use case decided."""

    verdict: ReviewStartVerdict
    gate: ReviewDecision | None = None
    no_plan_reason: Reason = Reason.NONE
    binding: PlanBindingRefusal | None = None
    facts: ReviewFacts | None = None

    @property
    def is_allowed(self) -> bool:
        """Whether the Reviewer may start, per ReviewStartOutcome.cs:34."""
        return self.verdict is ReviewStartVerdict.ALLOWED

    @property
    def reason(self) -> Reason:
        """Gate or missing plan pull request reason, per ReviewStartOutcome.cs:37."""
        return self.gate.next.reason if self.gate is not None else self.no_plan_reason

    @property
    def files(self) -> tuple[str, ...]:
        """Files named by a gate block, per ReviewStartOutcome.cs:40."""
        return self.gate.files if self.gate is not None else ()

    @property
    def next(self) -> Transition | None:
        """The gate transition unless the binding alone refused, per ReviewStartOutcome.cs:43."""
        if self.binding is not None:
            return None
        return self.gate.next if self.gate is not None else Transition.block(self.no_plan_reason)


def no_plan_pull_request() -> ReviewStartOutcome:
    """Return the missing-plan block, per ReviewStartOutcome.cs:45-46."""
    return ReviewStartOutcome(ReviewStartVerdict.BLOCKED, no_plan_reason=Reason.NO_PLAN_PULL_REQUEST_FOR_REVIEW)


def decided(gate: ReviewDecision, facts: ReviewFacts, binding: PlanBindingRefusal | None) -> ReviewStartOutcome:
    """Combine the gate and binding decisions, per ReviewStartOutcome.cs:48-56."""
    allowed = gate.next.outcome.name == "DISPATCH" and binding is None
    return ReviewStartOutcome(
        ReviewStartVerdict.ALLOWED if allowed else ReviewStartVerdict.BLOCKED, gate=gate, binding=binding, facts=facts
    )
