"""Human event result categories, from Requests/HumanEventVerdict.cs:3-13."""

from enum import Enum, auto


class HumanEventVerdict(Enum):
    """Whether an event was ignored, decided, or routed elsewhere, per HumanEventVerdict.cs:4-13."""

    IGNORED = auto()
    DECIDED = auto()
    OTHER_ROUTE = auto()
