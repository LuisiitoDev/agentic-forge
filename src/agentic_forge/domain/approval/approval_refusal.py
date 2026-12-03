"""Approval refusal reasons from Approval/ApprovalRefusal.cs:5-18."""

from enum import Enum, auto


class ApprovalRefusal(Enum):
    """Reasons an approval policy can refuse, in C# declaration order."""

    NOT_AWAITING_APPROVAL = auto()
    REQUESTER_UNKNOWN = auto()
    SELF_APPROVAL = auto()
    NO_PLAN_PULL_REQUEST = auto()
    NO_PLANNER_RESULT = auto()
    PLAN_NOT_READY_FOR_REVIEW = auto()
    PLAN_PATHS_UNREADABLE = auto()
    SENSITIVE_NEEDS_ADMIN_OR_MAINTAIN = auto()
    NO_DECLARED_PATHS = auto()
    INFRASTRUCTURE_TASKS = auto()
