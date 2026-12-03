"""Sensitive path approval rule from Approval/SensitiveApprovalRule.cs:11-40."""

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


class SensitiveApprovalRule(PlanApprovalRule):
    """Require admin or maintain approval for plans touching sensitive paths."""

    def check(self, facts: ApprovalFacts, policy: ApprovalPolicy, plan: PlanFacts) -> ApprovalDecision | None:
        """Check readable declared and changed paths, matching SensitiveApprovalRule.cs:14-32."""
        if not policy.sensitive_paths.is_configured:
            return None
        if plan.declared_paths is None or facts.changed_paths is None:
            return ApprovalDecision.refused(ApprovalRefusal.PLAN_PATHS_UNREADABLE)
        hits = sorted(
            set(policy.sensitive_paths.hits((*plan.declared_paths, *facts.changed_paths))),
            key=lambda path: path.encode("utf-16-be", "surrogatepass"),
        )
        approver_may_approve = self._is_admin_or_maintain(facts.approver_role)
        if hits and not approver_may_approve:
            return ApprovalDecision.refused(ApprovalRefusal.SENSITIVE_NEEDS_ADMIN_OR_MAINTAIN, tuple(hits))
        return None

    @staticmethod
    def _is_admin_or_maintain(role: str) -> bool:
        """Compare trimmed role with ordinal case, as SensitiveApprovalRule.cs:35-37 specifies."""
        return dotnet_trim(role) in ("admin", "maintain")
