"""Infrastructure task rule from Approval/InfrastructureTasksRule.cs:5-10."""

from __future__ import annotations

from typing import TYPE_CHECKING

from agentic_forge.domain.approval._plan_approval_rule import PlanApprovalRule
from agentic_forge.domain.approval.approval_decision import ApprovalDecision
from agentic_forge.domain.approval.approval_facts import ApprovalFacts
from agentic_forge.domain.approval.approval_refusal import ApprovalRefusal
from agentic_forge.domain.approval.plan_facts import PlanFacts
from agentic_forge.domain.approval.task_count import is_positive

if TYPE_CHECKING:
    from agentic_forge.domain.approval.approval_policy import ApprovalPolicy


class InfrastructureTasksRule(PlanApprovalRule):
    """Refuse approval when the plan has infrastructure tasks."""

    def check(self, facts: ApprovalFacts, policy: ApprovalPolicy, plan: PlanFacts) -> ApprovalDecision | None:
        """Return InfrastructureTasks for a positive count, as InfrastructureTasksRule.cs:7 specifies."""
        return ApprovalDecision.refused(ApprovalRefusal.INFRASTRUCTURE_TASKS) if is_positive(plan.infra_tasks) else None
