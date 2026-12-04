"""Whether intake dispatches or ignores, from IntakeOutcome.cs:3-7."""

from enum import Enum, auto


class IntakeOutcome(Enum):
    """The two intake outcomes."""

    DISPATCH = auto()
    IGNORE = auto()
