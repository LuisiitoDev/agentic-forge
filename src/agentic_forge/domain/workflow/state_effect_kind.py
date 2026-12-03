"""Kinds of state-label effects from Workflow/StateEffectKind.cs:5-21."""

from enum import Enum, auto


class StateEffectKind(Enum):
    """State-label operation, from StateEffectKind.cs:5-21."""

    KEEP = auto()
    CLEAR = auto()
    SET = auto()
    REMOVE = auto()
