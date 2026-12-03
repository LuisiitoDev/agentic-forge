"""Human event input, from Requests/HumanEvent.cs:3-14."""

from dataclasses import dataclass


@dataclass(frozen=True)
class HumanEvent:
    """Untrusted workflow event fields, preserved exactly, per Requests/HumanEvent.cs:14."""

    event_action: str
    label: str
    sender: str
    label_confirmed: bool
