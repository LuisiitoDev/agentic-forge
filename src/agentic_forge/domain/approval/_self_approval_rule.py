"""Requester/sender rule from Approval/SelfApprovalRule.cs:7-23."""

from __future__ import annotations

from typing import TYPE_CHECKING

from agentic_forge.domain.approval._approval_rule import ApprovalRule
from agentic_forge.domain.approval.approval_decision import ApprovalDecision
from agentic_forge.domain.approval.approval_facts import ApprovalFacts
from agentic_forge.domain.approval.approval_refusal import ApprovalRefusal
from agentic_forge.domain.text import invariant_lower

if TYPE_CHECKING:
    from agentic_forge.domain.approval.approval_policy import ApprovalPolicy


class SelfApprovalRule(ApprovalRule):
    """Require a different requester and approver unless self-approval is enabled."""

    def refusal(self, facts: ApprovalFacts, policy: ApprovalPolicy) -> ApprovalDecision | None:
        """Compare lowercased logins without trimming, as SelfApprovalRule.cs:10-21 specifies."""
        if policy.allow_self_approval:
            return None
        if facts.requester == "":
            return ApprovalDecision.refused(ApprovalRefusal.REQUESTER_UNKNOWN)
        return (
            ApprovalDecision.refused(ApprovalRefusal.SELF_APPROVAL)
            if invariant_lower(facts.requester) == invariant_lower(facts.sender)
            else None
        )
