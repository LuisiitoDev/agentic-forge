"""Decide after an agent run, from Requests/DecideAfterAgentRun.cs:22-83."""

from agentic_forge.application.ports.agent_result_reader import AgentResultReader
from agentic_forge.application.ports.github_reader import GitHubReader
from agentic_forge.application.ports.issue_comment import IssueComment
from agentic_forge.application.ports.request_ref import RequestRef
from agentic_forge.application.ports.workflow_runs import WorkflowRuns
from agentic_forge.application.requests.agent_run_decision import AgentRunDecision
from agentic_forge.domain.text import invariant_lower
from agentic_forge.domain.workflow.agent_run import AgentRun
from agentic_forge.domain.workflow.result_comment import ResultComment
from agentic_forge.domain.workflow.result_trust import latest, stage_of
from agentic_forge.domain.workflow.stage import Stage
from agentic_forge.domain.workflow.stage_rules import after_run


class DecideAfterAgentRun:
    """Read-only after-run use case, per DecideAfterAgentRun.cs:22-83."""

    def __init__(self, github: GitHubReader, runs: WorkflowRuns, results: AgentResultReader, bot_login: str) -> None:
        """Store dependencies in guard order, per DecideAfterAgentRun.cs:30-36."""
        for value, label in ((github, "github"), (runs, "runs"), (results, "results"), (bot_login, "bot_login")):
            if value is None:
                raise TypeError(f"{label} cannot be None")
        self._github = github
        self._runs = runs
        self._results = results
        self._bot_login = bot_login

    def execute(self, request: RequestRef, stage: Stage, run_id: int) -> AgentRunDecision:
        """Gather run facts and decide the transition, per DecideAfterAgentRun.cs:39-56."""
        if request is None:
            raise TypeError("request cannot be None")
        run = self._runs.get_run(run_id)
        plan = self._github.find_open_plan_pull_request(request)
        comments = list(self._github.get_comments(request.repository, request.issue))
        if plan is not None:
            comments.extend(self._github.get_comments(request.repository, plan.number))
        latest_result = latest((self._to_result_comment(comment) for comment in comments), self._bot_login, stage)
        usable = run is not None and run.status == "completed" and bool(run.run_started_at)
        conclusion = run.conclusion or "" if usable and run is not None else ""
        facts = AgentRun(
            conclusion,
            stage,
            latest_result,
            run.run_started_at or "" if run is not None else "",
            plan is not None,
        )
        return AgentRunDecision(stage, after_run(facts), facts)

    def _to_result_comment(self, comment: IssueComment) -> ResultComment:
        """Read only bot-authored stage candidates, per DecideAfterAgentRun.cs:67-72."""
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
