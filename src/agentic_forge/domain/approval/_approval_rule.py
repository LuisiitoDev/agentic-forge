"""Approval rule interface from Approval/ApprovalRule.cs:5-13."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

from agentic_forge.domain.approval.approval_decision import ApprovalDecision
from agentic_forge.domain.approval.approval_facts import ApprovalFacts

if TYPE_CHECKING:
    from agentic_forge.domain.approval.approval_policy import ApprovalPolicy


class ApprovalRule(ABC):
    """One strategy that either returns a refusal or passes."""

    @abstractmethod
    def refusal(self, facts: ApprovalFacts, policy: ApprovalPolicy) -> ApprovalDecision | None:
        """Return this rule's refusal, if any."""
