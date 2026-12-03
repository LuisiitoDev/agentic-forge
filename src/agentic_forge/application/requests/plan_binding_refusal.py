"""Plan commit binding refusal reasons, from Requests/PlanBindingRefusal.cs:3-16."""

from enum import Enum, auto


class PlanBindingRefusal(Enum):
    """Why a policy-approved plan binding was refused."""

    PLAN_COMMIT_MISMATCH = auto()
    PLAN_COMMIT_MALFORMED = auto()
    NOT_DESCENDANT = auto()
    COMMITS_BY_OTHERS = auto()
    HISTORY_UNREADABLE = auto()
