"""Reasons a label event sender was not confirmed, from Requests/LabelSenderRefusal.cs:3-16."""

from enum import Enum, auto


class LabelSenderRefusal(Enum):
    """Fail-closed refusal reasons, from Requests/LabelSenderRefusal.cs:4-16."""

    LABEL_NOT_ON_ISSUE = auto()
    EVENTS_UNREADABLE = auto()
    NO_MATCHING_EVENT = auto()
    ACTOR_MISMATCH = auto()
