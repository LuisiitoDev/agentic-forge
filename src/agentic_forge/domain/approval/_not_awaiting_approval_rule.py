"""Spec-review presence rule from Approval/NotAwaitingApprovalRule.cs:5-10."""

from __future__ import annotations

from typing import TYPE_CHECKING

from agentic_forge.domain.approval._approval_rule import ApprovalRule
from agentic_forge.domain.approval.approval_decision import ApprovalDecision
from agentic_forge.domain.approval.approval_facts import ApprovalFacts
from agentic_forge.domain.approval.approval_refusal import ApprovalRefusal

if TYPE_CHECKING:
    from agentic_forge.domain.approval.approval_policy import ApprovalPolicy


class NotAwaitingApprovalRule(ApprovalRule):
    """Require the request to have the spec-review label."""

    def refusal(self, facts: ApprovalFacts, policy: ApprovalPolicy) -> ApprovalDecision | None:
        """Return NotAwaitingApproval when spec-review is absent, per NotAwaitingApprovalRule.cs:7."""
        return None if facts.spec_review_present else ApprovalDecision.refused(ApprovalRefusal.NOT_AWAITING_APPROVAL)
