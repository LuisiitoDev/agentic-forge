"""Reason codes from Workflow/Reason.cs:5-39."""

from enum import Enum, auto


class Reason(Enum):
    """Codes for ignored, held, or blocked decisions, from Reason.cs:5-39."""

    NONE = auto()
    RUN_ENDED = auto()
    NO_RESULT = auto()
    NO_PULL_REQUEST = auto()
    AGENT_BLOCKED = auto()
    UNKNOWN_STATUS = auto()
    NO_STAGE_TO_CONTINUE = auto()
    NO_PLAN_PULL_REQUEST_FOR_REVIEW = auto()
    NOT_BLOCKED = auto()
    NOT_A_HUMAN_EVENT = auto()
    LABEL_NOT_CONFIRMED = auto()
    SENDER_NOT_AUTHORISED = auto()
    FORGE_LABEL_GONE = auto()
    IN_PROGRESS = auto()
    NOT_WAITING_FOR_CLARIFICATION = auto()
    FILES_UNREADABLE = auto()
    PLAN_UNREADABLE = auto()
    OUT_OF_SCOPE = auto()
    UNAPPROVED_SENSITIVE = auto()
    NO_APPLICATION_TASKS = auto()
