"""Issue event fake mirroring Requests/FakeIssueEvents.cs:9-20."""

from agentic_forge.application.ports.issue_event import IssueEvent
from agentic_forge.application.ports.request_ref import RequestRef


class FakeIssueEvents:
    """Return the configured event list and count every read."""

    def __init__(self) -> None:
        self.events: list[IssueEvent] | None = []
        self.reads = 0

    def get_events(self, request: RequestRef) -> list[IssueEvent] | None:
        self.reads += 1
        return self.events
