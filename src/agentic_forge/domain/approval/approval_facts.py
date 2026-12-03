"""Facts gathered by the Application for an approval, from Approval/ApprovalFacts.cs:5-13."""

from dataclasses import dataclass

from agentic_forge.domain.approval.plan_facts import PlanFacts


@dataclass(frozen=True)
class ApprovalFacts:
    """Inputs to the approval rules; null changed paths mean they were unreadable."""

    sender: str
    spec_review_present: bool
    requester: str
    plan_pr_open: bool
    plan: PlanFacts | None
    changed_paths: tuple[str, ...] | None
    approver_role: str
