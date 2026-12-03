"""Agent stages from Workflow/Stage.cs:5-13."""

from enum import Enum, auto


class Stage(Enum):
    """The four fixed agent stages, from Stage.cs:5-13."""

    BA = auto()
    PLANNER = auto()
    CODER = auto()
    REVIEWER = auto()
