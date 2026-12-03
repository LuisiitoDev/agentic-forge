"""Human-event routes from Workflow/HumanRoute.cs:5-13."""

from enum import Enum, auto


class HumanRoute(Enum):
    """Route for a confirmed human label event, from HumanRoute.cs:5-13."""

    IGNORED = auto()
    START_REQUEST = auto()
    APPROVE = auto()
    RESUME = auto()
    RETRY = auto()
