"""Transition outcomes from Workflow/Outcome.cs:5-23."""

from enum import Enum, auto


class Outcome(Enum):
    """What a workflow decision does, from Outcome.cs:5-23."""

    IGNORED = auto()
    DISPATCH = auto()
    REVIEW = auto()
    HOLD = auto()
    BLOCKED = auto()
