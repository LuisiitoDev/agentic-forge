"""Application dispatch fields, from IntakeDispatch.cs:3-16."""

from dataclasses import dataclass


@dataclass(frozen=True)
class IntakeDispatch:
    """The fields of one dispatch, from intake.cs:86-90."""

    event: str
    action: str
    target: str
    issue: int
    sender: str
    delivery: str
    label: str
