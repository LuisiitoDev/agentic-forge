"""Approval decision result, from Requests/ApprovalOutcome.cs:8-61."""

from dataclasses import dataclass

from agentic_forge.application.requests.approval_verdict import ApprovalVerdict
from agentic_forge.application.requests.plan_binding_refusal import PlanBindingRefusal
from agentic_forge.domain.approval.approval_decision import ApprovalDecision
from agentic_forge.domain.approval.approval_facts import ApprovalFacts
from agentic_forge.domain.approval.approval_refusal import ApprovalRefusal
from agentic_forge.domain.workflow.reason import Reason
from agentic_forge.domain.workflow.transition import Transition


@dataclass(frozen=True)
class ApprovalOutcome:
    """What the approval use case decided; no writes have occurred."""

    verdict: ApprovalVerdict
    ignored_reason: Reason = Reason.NONE
    policy: ApprovalDecision | None = None
    binding: PlanBindingRefusal | None = None
    facts: ApprovalFacts | None = None

    @property
    def refusal(self) -> ApprovalRefusal | None:
        """Policy refusal, if the policy refused."""
        return self.policy.refusal if self.policy is not None else None

    @property
    def is_honoured(self) -> bool:
        """Whether the approval stands, per ApprovalOutcome.cs:37."""
        return self.verdict is ApprovalVerdict.HONOURED

    @property
    def removes_ready_for_dev(self) -> bool:
        """Whether refusal removes the label, per ApprovalOutcome.cs:40."""
        return self.verdict is ApprovalVerdict.REFUSED

    @property
    def next(self) -> Transition | None:
        """Transition for an honoured approval, per ApprovalOutcome.cs:43-44."""
        return self.policy.next if self.is_honoured and self.policy is not None else None


def ignored(reason: Reason) -> ApprovalOutcome:
    """Build an ignored result, per ApprovalOutcome.cs:49-50."""
    return ApprovalOutcome(ApprovalVerdict.IGNORED, ignored_reason=reason)


def decided(policy: ApprovalDecision, facts: ApprovalFacts, binding: PlanBindingRefusal | None) -> ApprovalOutcome:
    """Build the policy and binding result, per ApprovalOutcome.cs:52-60."""
    verdict = ApprovalVerdict.HONOURED if policy.is_approved and binding is None else ApprovalVerdict.REFUSED
    return ApprovalOutcome(verdict, policy=policy, binding=binding, facts=facts)
