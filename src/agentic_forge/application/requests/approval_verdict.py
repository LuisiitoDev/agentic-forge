"""Approval outcome categories, from Requests/ApprovalVerdict.cs:3-13."""

from enum import Enum, auto


class ApprovalVerdict(Enum):
    """What the approval decision concluded."""

    HONOURED = auto()
    REFUSED = auto()
    IGNORED = auto()
