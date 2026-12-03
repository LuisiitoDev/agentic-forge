"""Planner readiness rule from Approval/PlanStatusRule.cs:5-10."""

from __future__ import annotations

from typing import TYPE_CHECKING

from agentic_forge.domain.approval._plan_approval_rule import PlanApprovalRule
from agentic_forge.domain.approval.approval_decision import ApprovalDecision
from agentic_forge.domain.approval.approval_facts import ApprovalFacts
from agentic_forge.domain.approval.approval_refusal import ApprovalRefusal
from agentic_forge.domain.approval.plan_facts import PlanFacts
from agentic_forge.domain.workflow.agent_status import AgentStatus

if TYPE_CHECKING:
    from agentic_forge.domain.approval.approval_policy import ApprovalPolicy


class PlanStatusRule(PlanApprovalRule):
    """Require the Planner result to be ready for review."""

    def check(self, facts: ApprovalFacts, policy: ApprovalPolicy, plan: PlanFacts) -> ApprovalDecision | None:
        """Return PlanNotReadyForReview for other statuses, as PlanStatusRule.cs:8-9 specifies."""
        return (
            None
            if plan.status is AgentStatus.READY_FOR_REVIEW
            else ApprovalDecision.refused(ApprovalRefusal.PLAN_NOT_READY_FOR_REVIEW)
        )
