"""Result destinations from Workflow/ResultThread.cs:5-11."""

from enum import Enum, auto


class ResultThread(Enum):
    """Where a dispatched agent posts its result, from ResultThread.cs:5-11."""

    ISSUE = auto()
    PLAN_PULL_REQUEST = auto()
