"""Issue event reader port, from IIssueEvents.cs:10-18."""

from typing import Protocol

from agentic_forge.application.ports.issue_event import IssueEvent
from agentic_forge.application.ports.request_ref import RequestRef


class IssueEvents(Protocol):
    """Reads the issue event log; null means it could not be read."""

    def get_events(self, request: RequestRef) -> list[IssueEvent] | tuple[IssueEvent, ...] | None: ...
