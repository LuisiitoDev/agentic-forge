"""Base for checks requiring a plan, from Approval/PlanApprovalRule.cs:5-17."""

from __future__ import annotations

from abc import abstractmethod
from typing import TYPE_CHECKING

from agentic_forge.domain.approval._approval_rule import ApprovalRule
from agentic_forge.domain.approval.approval_decision import ApprovalDecision
from agentic_forge.domain.approval.approval_facts import ApprovalFacts
from agentic_forge.domain.approval.approval_refusal import ApprovalRefusal
from agentic_forge.domain.approval.plan_facts import PlanFacts

if TYPE_CHECKING:
    from agentic_forge.domain.approval.approval_policy import ApprovalPolicy


class PlanApprovalRule(ApprovalRule):
    """Return NoPlannerResult for a missing plan, otherwise check the plan."""

    def refusal(self, facts: ApprovalFacts, policy: ApprovalPolicy) -> ApprovalDecision | None:
        """Apply the common missing-plan refusal, as PlanApprovalRule.cs:11-12 specifies."""
        if facts.plan is None:
            return ApprovalDecision.refused(ApprovalRefusal.NO_PLANNER_RESULT)
        return self.check(facts, policy, facts.plan)

    @abstractmethod
    def check(self, facts: ApprovalFacts, policy: ApprovalPolicy, plan: PlanFacts) -> ApprovalDecision | None:
        """Evaluate a present plan."""
