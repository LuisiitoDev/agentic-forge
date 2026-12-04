"""Fixed reasons for ignoring an event, from IntakeIgnoreReason.cs:3-35."""

from enum import Enum, auto


class IntakeIgnoreReason(Enum):
    """Intake's ordered reasons, from intake.cs:53-85."""

    NONE = auto()
    EVENT_NOT_HANDLED = auto()
    SENDER_IS_BOT = auto()
    MALFORMED_TARGET = auto()
    MALFORMED_SENDER = auto()
    MALFORMED_ISSUE_NUMBER = auto()
    PULL_REQUEST = auto()
    LABEL_NOT_HANDLED = auto()
    LABEL_NOT_ON_A_REQUEST = auto()
