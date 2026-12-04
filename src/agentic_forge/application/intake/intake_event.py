"""Application input, from IntakeEvent.cs:3-28."""

from dataclasses import dataclass


@dataclass(frozen=True)
class IntakeEvent:
    """Environment facts needed to decide one issue event."""

    event_name: str
    action: str
    repo: str
    sender: str
    sender_type: str
    issue: str
    is_pull_request: bool
    label: str
    issue_labels: tuple[str, ...]
    bot_login: str
    delivery: str
