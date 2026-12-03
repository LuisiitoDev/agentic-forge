"""Decide a human label event, from Requests/DecideHumanEvent.cs:37-114."""

from agentic_forge.application.ports.github_reader import GitHubReader
from agentic_forge.application.ports.request_ref import RequestRef
from agentic_forge.application.requests.human_event import HumanEvent
from agentic_forge.application.requests.human_event_outcome import (
    HumanEventOutcome,
    from_transition,
    ignored,
    other_route,
)
from agentic_forge.domain.approval.writer_facts import WriterFacts
from agentic_forge.domain.workflow.human_event_gate import evaluate
from agentic_forge.domain.workflow.human_route import HumanRoute
from agentic_forge.domain.workflow.reason import Reason
from agentic_forge.domain.workflow.result_comment import ResultComment
from agentic_forge.domain.workflow.result_trust import latest
from agentic_forge.domain.workflow.stage import Stage
from agentic_forge.domain.workflow.stage_rules import resume, start_request
from agentic_forge.domain.workflow.state_label import StateLabel
from agentic_forge.domain.workflow.state_labels import name as state_label_name


class DecideHumanEvent:
    """Read-only human event use case, per DecideHumanEvent.cs:37-114."""

    def __init__(self, github: GitHubReader, bot_login: str) -> None:
        """Store dependencies in guard order, per DecideHumanEvent.cs:43-47."""
        if github is None:
            raise TypeError("github cannot be None")
        if bot_login is None:
            raise TypeError("bot_login cannot be None")
        self._github = github
        self._bot_login = bot_login

    def execute(self, request: RequestRef, human_event: HumanEvent) -> HumanEventOutcome:
        """Route and decide an event, per DecideHumanEvent.cs:50-75."""
        if request is None:
            raise TypeError("request cannot be None")
        if human_event is None:
            raise TypeError("human_event cannot be None")
        gate = evaluate(
            human_event.event_action,
            human_event.label,
            human_event.label_confirmed,
            WriterFacts(human_event.sender, None, None),
        )
        if gate.reason is Reason.SENDER_NOT_AUTHORISED:
            gate = evaluate(
                human_event.event_action,
                human_event.label,
                human_event.label_confirmed,
                self._github.get_writer(request.repository, human_event.sender),
            )
        if gate.route is HumanRoute.IGNORED:
            return ignored(HumanRoute.IGNORED, gate.reason)
        if gate.route is HumanRoute.START_REQUEST:
            labels = self._github.get_labels(request)
            states = {state for state in StateLabel if state_label_name(state) in labels}
            return from_transition(gate.route, gate.consumed_label, start_request("forge" in labels, states))
        if gate.route is HumanRoute.RESUME:
            return self._resume(request, gate.route, gate.consumed_label)
        return other_route(gate.route, gate.consumed_label)

    def _resume(self, request: RequestRef, route: HumanRoute, consumed: str | None) -> HumanEventOutcome:
        """Gather resume facts in C# order, per DecideHumanEvent.cs:85-109."""
        labels = self._github.get_labels(request)
        if state_label_name(StateLabel.NEEDS_CLARIFICATION) not in labels:
            return from_transition(route, consumed, resume(False, None, None, False))
        plan = self._github.find_open_plan_pull_request(request)
        comments = list(self._github.get_comments(request.repository, request.issue))
        if plan is not None:
            comments.extend(self._github.get_comments(request.repository, plan.number))
        results = [ResultComment(comment.author, comment.created_at, comment.body, "") for comment in comments]
        transition = resume(
            True,
            latest(results, self._bot_login, Stage.BA),
            latest(results, self._bot_login, Stage.PLANNER),
            plan is not None,
        )
        return from_transition(route, consumed, transition)
