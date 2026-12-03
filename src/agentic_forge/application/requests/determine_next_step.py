"""Determine a blocked request's next stage, from Requests/DetermineNextStep.cs:24-81."""

from agentic_forge.application.ports.agent_result_reader import AgentResultReader
from agentic_forge.application.ports.github_reader import GitHubReader
from agentic_forge.application.ports.issue_comment import IssueComment
from agentic_forge.application.ports.request_ref import RequestRef
from agentic_forge.application.requests.next_step_decision import NextStepDecision
from agentic_forge.domain.text import invariant_lower
from agentic_forge.domain.workflow.result_comment import ResultComment
from agentic_forge.domain.workflow.result_trust import stage_of, trusted
from agentic_forge.domain.workflow.retry_facts import RetryFacts
from agentic_forge.domain.workflow.stage_rules import retry
from agentic_forge.domain.workflow.state_label import StateLabel
from agentic_forge.domain.workflow.state_labels import name as state_label_name


class DetermineNextStep:
    """Read-only retry use case, per DetermineNextStep.cs:24-81."""

    def __init__(self, github: GitHubReader, results: AgentResultReader, bot_login: str) -> None:
        """Store dependencies in guard order, per DetermineNextStep.cs:33-38."""
        for value, label in ((github, "github"), (results, "results"), (bot_login, "bot_login")):
            if value is None:
                raise TypeError(f"{label} cannot be None")
        self._github = github
        self._results = results
        self._bot_login = bot_login

    def execute(self, request: RequestRef) -> NextStepDecision:
        """Read labels, plan and comments in order, per DetermineNextStep.cs:41-59."""
        if request is None:
            raise TypeError("request cannot be None")
        labels = self._github.get_labels(request)
        plan = self._github.find_open_plan_pull_request(request)
        comments = list(self._github.get_comments(request.repository, request.issue))
        if plan is not None:
            comments.extend(self._github.get_comments(request.repository, plan.number))
        results = trusted((self._to_result_comment(comment) for comment in comments), self._bot_login)
        newest = results[-1] if results else None
        state_names = {state_label_name(state): state for state in StateLabel}
        facts = RetryFacts(
            frozenset(state for label, state in state_names.items() if label in labels),
            newest,
            plan is not None,
            "ready-for-dev" in labels,
        )
        return NextStepDecision(retry(facts), facts)

    def _to_result_comment(self, comment: IssueComment) -> ResultComment:
        """Read only bot-authored comments with stage headings, per DetermineNextStep.cs:65-71."""
        stage = stage_of(comment.body)
        status = ""
        if stage is not None and comment.author == self._bot_login:
            reading = self._results.read(comment.body)
            if (
                reading.is_valid
                and reading.agent is not None
                and invariant_lower(reading.agent) == invariant_lower(stage.name)
            ):
                status = reading.status or ""
        return ResultComment(comment.author, comment.created_at, comment.body, status)
