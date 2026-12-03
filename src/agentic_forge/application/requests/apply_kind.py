"""Apply result kinds from Requests/ApplyKind.cs:4-22."""

from enum import Enum, auto


class ApplyKind(Enum):
    """What applying a transition did, per Requests/ApplyKind.cs:4-22."""

    IGNORED = auto()
    HELD = auto()
    REVIEW_PENDING = auto()
    DISPATCHED = auto()
    ALREADY_DISPATCHED = auto()
    BLOCKED = auto()
