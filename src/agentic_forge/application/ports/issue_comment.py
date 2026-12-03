"""GitHub comment data, from Ports/IssueComment.cs:3-4."""

from dataclasses import dataclass


@dataclass(frozen=True)
class IssueComment:
    """A comment as read from GitHub."""

    author: str | None
    created_at: str
    body: str
