"""Read issue events, following GhIssueEvents.cs:17-99."""

from agentic_forge.application.ports.issue_event import IssueEvent
from agentic_forge.application.ports.issue_events import IssueEvents
from agentic_forge.application.ports.request_ref import RequestRef
from agentic_forge.infrastructure.github.gh_inputs import is_label, is_login, is_repository
from agentic_forge.infrastructure.github.gh_json import parse_values, text
from agentic_forge.infrastructure.github.gh_runner import GhRunner

_PROJECTION = ".[] | {event: .event, label: .label.name, actor: .actor.login}"


class GhIssueEvents(IssueEvents):
    """Synchronous event reader, from GhIssueEvents.cs:17-99."""

    def __init__(self, runner: GhRunner) -> None:
        if runner is None:
            raise TypeError("runner")
        self._runner = runner

    def get_events(self, request: RequestRef) -> list[IssueEvent] | None:
        if request is None or request.issue <= 0 or not is_repository(request.repository):
            return None
        try:
            result = self._runner.run(
                ("api", f"repos/{request.repository}/issues/{request.issue}/events", "--paginate", "--jq", _PROJECTION)
            )
        except InterruptedError:
            raise
        except (RuntimeError, OSError):
            return None
        values = parse_values(result.stdout) if result.succeeded else None
        if values is None:
            return None
        events: list[IssueEvent] = []
        for value in values:
            if not isinstance(value, dict):
                return None
            kind = text(value, "event")
            if kind is None or not 0 < len(kind) <= 50 or any(char != "_" and not "a" <= char <= "z" for char in kind):
                continue
            label, actor = text(value, "label"), text(value, "actor")
            events.append(IssueEvent(kind, label if is_label(label) else None, actor if is_login(actor) else None))
        return events
