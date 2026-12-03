"""Confirm a label sender against the issue event log, from Requests/ConfirmLabelSender.cs:22-79."""

from agentic_forge.application.ports.github_reader import GitHubReader
from agentic_forge.application.ports.issue_events import IssueEvents
from agentic_forge.application.ports.request_ref import RequestRef
from agentic_forge.application.requests.label_sender_outcome import LabelSenderOutcome, confirmed, refused
from agentic_forge.application.requests.label_sender_refusal import LabelSenderRefusal
from agentic_forge.domain.text import dotnet_trim, invariant_lower


class ConfirmLabelSender:
    """Read-only confirmation use case, per ConfirmLabelSender.cs:22-79."""

    def __init__(self, github: GitHubReader, events: IssueEvents) -> None:
        """Store the two ports, guarding them in C# order, per ConfirmLabelSender.cs:30-34."""
        if github is None:
            raise TypeError("github cannot be None")
        if events is None:
            raise TypeError("events cannot be None")
        self._github = github
        self._events = events

    def execute(self, request: RequestRef, label: str, sender: str) -> LabelSenderOutcome:
        """Confirm the latest matching label event, per ConfirmLabelSender.cs:37-78."""
        if request is None:
            raise TypeError("request cannot be None")
        if label is None:
            raise TypeError("label cannot be None")
        if sender is None:
            raise TypeError("sender cannot be None")
        if label == "":
            return refused(LabelSenderRefusal.LABEL_NOT_ON_ISSUE)
        labels = self._github.get_labels(request)
        if label not in labels:
            return refused(LabelSenderRefusal.LABEL_NOT_ON_ISSUE)
        events = self._events.get_events(request)
        if events is None:
            return refused(LabelSenderRefusal.EVENTS_UNREADABLE)
        latest = None
        for candidate in events:
            if candidate.kind == "labeled" and candidate.label == label:
                latest = candidate
        if latest is None:
            return refused(LabelSenderRefusal.NO_MATCHING_EVENT)
        actor = dotnet_trim(latest.actor) if latest.actor is not None else ""
        return (
            confirmed()
            if actor and invariant_lower(actor) == invariant_lower(sender)
            else refused(LabelSenderRefusal.ACTOR_MISMATCH)
        )
