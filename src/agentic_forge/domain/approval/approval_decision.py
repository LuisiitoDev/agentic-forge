"""Approval results from Approval/ApprovalDecision.cs:9-27."""

from dataclasses import dataclass

from agentic_forge.domain.approval.approval_refusal import ApprovalRefusal
from agentic_forge.domain.workflow.transition import Transition


@dataclass(frozen=True)
class ApprovalDecision:
    """A refusal or the transition to apply after an approval."""

    refusal: ApprovalRefusal | None = None
    sensitive_paths: tuple[str, ...] = ()
    next: Transition | None = None

    @property
    def is_approved(self) -> bool:
        """Whether no refusal was returned, as ApprovalDecision.cs:19 specifies."""
        return self.refusal is None

    @property
    def removes_ready_for_dev(self) -> bool:
        """Whether refusal removes ready-for-dev, as ApprovalDecision.cs:21 specifies."""
        return self.refusal is not None

    @classmethod
    def refused(cls, refusal: ApprovalRefusal, sensitive_paths: tuple[str, ...] | None = None) -> "ApprovalDecision":
        """Create a refusal, as ApprovalDecision.cs:23-24 specifies."""
        return cls(refusal=refusal, sensitive_paths=() if sensitive_paths is None else sensitive_paths)

    @classmethod
    def accepted(cls, next_transition: Transition) -> "ApprovalDecision":
        """Create an accepted decision, as ApprovalDecision.cs:26 specifies."""
        return cls(next=next_transition)
