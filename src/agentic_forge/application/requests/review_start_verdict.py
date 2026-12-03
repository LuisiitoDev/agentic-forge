"""Review start outcome categories, from Requests/ReviewStartVerdict.cs:3-12."""

from enum import Enum, auto


class ReviewStartVerdict(Enum):
    """What the review start use case concluded."""

    ALLOWED = auto()
    BLOCKED = auto()
