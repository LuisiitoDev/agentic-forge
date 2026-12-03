"""Plan pull request rule from Approval/PlanPullRequestRule.cs:5-10."""

from __future__ import annotations

from typing import TYPE_CHECKING

from agentic_forge.domain.approval._approval_rule import ApprovalRule
from agentic_forge.domain.approval.approval_decision import ApprovalDecision
from agentic_forge.domain.approval.approval_facts import ApprovalFacts
from agentic_forge.domain.approval.approval_refusal import ApprovalRefusal

if TYPE_CHECKING:
    from agentic_forge.domain.approval.approval_policy import ApprovalPolicy


class PlanPullRequestRule(ApprovalRule):
    """Require an open plan pull request."""

    def refusal(self, facts: ApprovalFacts, policy: ApprovalPolicy) -> ApprovalDecision | None:
        """Return NoPlanPullRequest when none is open, per PlanPullRequestRule.cs:7."""
        return None if facts.plan_pr_open else ApprovalDecision.refused(ApprovalRefusal.NO_PLAN_PULL_REQUEST)
