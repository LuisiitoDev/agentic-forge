"""Request state labels from Workflow/StateLabel.cs:8-16."""

from enum import Enum, auto


class StateLabel(Enum):
    """State labels on a request, from StateLabel.cs:8-16."""

    NEEDS_CLARIFICATION = auto()
    PLANNING = auto()
    SPEC_REVIEW = auto()
    NEEDS_REVIEW = auto()
    BLOCKED = auto()
