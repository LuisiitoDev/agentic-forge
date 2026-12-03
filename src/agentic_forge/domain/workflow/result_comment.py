"""A comment read by the Application, from Workflow/ResultComment.cs:7."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ResultComment:
    """Raw result comment data, from ResultComment.cs:7."""

    author: str | None
    created_at: str
    body: str
    status: str
