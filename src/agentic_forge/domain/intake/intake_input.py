"""Facts used by the intake rules, from intake.cs:50-91."""

from dataclasses import dataclass


@dataclass(frozen=True)
class IntakeInput:
    """One issue label event, with no title, body, or comment content."""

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
