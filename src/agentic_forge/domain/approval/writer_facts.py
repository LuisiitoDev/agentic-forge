"""Sender facts gathered by the Application, from Approval/WriterFacts.cs:5-7."""

from dataclasses import dataclass


@dataclass(frozen=True)
class WriterFacts:
    """Facts about the potential writer, following Approval/WriterFacts.cs:5-7."""

    login: str
    account_type: str | None
    permission: str | None
