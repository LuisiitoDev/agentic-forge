"""Declared-path rule from Approval/DeclaredPathsRule.cs:5-12."""

from __future__ import annotations

from typing import TYPE_CHECKING

from agentic_forge.domain.approval._plan_approval_rule import PlanApprovalRule
from agentic_forge.domain.approval.approval_decision import ApprovalDecision
from agentic_forge.domain.approval.approval_facts import ApprovalFacts
from agentic_forge.domain.approval.approval_refusal import ApprovalRefusal
from agentic_forge.domain.approval.plan_facts import PlanFacts
from agentic_forge.domain.text import dotnet_trim

if TYPE_CHECKING:
    from agentic_forge.domain.approval.approval_policy import ApprovalPolicy


class DeclaredPathsRule(PlanApprovalRule):
    """Require at least one nonblank declared path."""

    def check(self, facts: ApprovalFacts, policy: ApprovalPolicy, plan: PlanFacts) -> ApprovalDecision | None:
        """Return NoDeclaredPaths when no declaration is usable, as DeclaredPathsRule.cs:8-11 specifies."""
        return (
            None
            if plan.declared_paths is not None and any(dotnet_trim(path) != "" for path in plan.declared_paths)
            else ApprovalDecision.refused(ApprovalRefusal.NO_DECLARED_PATHS)
        )
