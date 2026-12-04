"""The dispatch contract, from intake.cs:86-90."""

from dataclasses import dataclass


@dataclass(frozen=True)
class DispatchPayload:
    """Fields sent to the engine in intake.cs:86-90 order."""

    event: str
    action: str
    target: str
    issue: int
    sender: str
    delivery: str
    label: str
