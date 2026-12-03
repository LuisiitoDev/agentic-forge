"""Dispatch and await workflows, following GhAgentDispatcher.cs:16-197."""

import re
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from agentic_forge.application.ports.agent_dispatch import AgentDispatch
from agentic_forge.application.ports.agent_dispatcher import AgentDispatcher
from agentic_forge.application.ports.agent_run_outcome import AgentRunOutcome
from agentic_forge.application.ports.agent_run_status import AgentRunStatus
from agentic_forge.application.ports.agent_wait import AgentWait
from agentic_forge.domain.text import DOTNET_WHITESPACE, dotnet_trim
from agentic_forge.infrastructure.github.gh_failed_error import GhFailedError
from agentic_forge.infrastructure.github.gh_inputs import _utf16_length, is_repository
from agentic_forge.infrastructure.github.gh_runner import GhRunner

_AGENT = re.compile(r"\A[a-z]+\Z", re.ASCII)
_RUN_ID = re.compile(r"\A[0-9]{1,20}\Z", re.ASCII)
_CONCLUSION = re.compile(r"\A[a-z_]{1,40}\Z", re.ASCII)
_REF = re.compile(r"\A[A-Za-z0-9_][A-Za-z0-9_.\-/]*\Z", re.ASCII)
_TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
_TIME_TOKEN = re.compile(r"\A[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z\Z", re.ASCII)
_READ_FILTER = '.status + " " + (.conclusion // "-") + " " + (.run_started_at // "-")'


class GhAgentDispatcher(AgentDispatcher):
    """Synchronous dispatcher matching GhAgentDispatcher.cs:16-197."""

    def __init__(
        self,
        runner: GhRunner,
        engine_repository: str,
        engine_ref: str,
        clock: Callable[[], datetime] | None = None,
        monotonic: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if runner is None:
            raise TypeError("runner")
        if not is_repository(engine_repository):
            raise ValueError("The engine repository is not owner/name.")
        if not self._is_ref(engine_ref):
            raise ValueError("The engine ref is not a plain branch or tag name.")
        self._runner, self._engine_repository, self._engine_ref = runner, engine_repository, engine_ref
        self._clock = clock or (lambda: datetime.now(UTC))
        self._monotonic, self._sleep = monotonic, sleep

    def dispatch_and_await(self, dispatch: AgentDispatch, wait: AgentWait) -> AgentRunOutcome:
        self._check(dispatch, wait)
        since, begun = self._clock(), self._monotonic()
        self._dispatch(dispatch)
        run_id_text: str | None = None
        title = f"forge-{dispatch.agent}-claude {dispatch.request.repository}#{dispatch.request.issue}"
        margin = (since - timedelta(seconds=30)).astimezone(UTC).strftime(_TIME_FORMAT)
        query = (
            f'[.workflow_runs[] | select(.display_title == "{title}" and .created_at >= "{margin}")]'
            " | sort_by(.created_at) | last | .id // empty"
        )
        for _ in range(wait.find_attempts):
            result = self._runner.run(
                (
                    "api",
                    f"repos/{self._engine_repository}/actions/workflows/forge-{dispatch.agent}-claude.yml/runs?event=workflow_dispatch&per_page=30",
                    "--jq",
                    query,
                )
            )
            candidate = dotnet_trim(result.stdout)
            run_id_text = candidate if result.succeeded and _RUN_ID.fullmatch(candidate) else None
            if run_id_text is not None:
                break
            self._sleep(wait.poll_interval.total_seconds())
        if run_id_text is None:
            return AgentRunOutcome(AgentRunStatus.NOT_STARTED, "", None, None)
        run_id = int(run_id_text)
        if run_id > 2**63 - 1:
            raise OverflowError("Value was either too large or too small for an Int64.")
        while True:
            completed = self._read_run(run_id_text)
            if completed is not None:
                conclusion, started_at = completed
                return AgentRunOutcome(AgentRunStatus.COMPLETED, conclusion, started_at, run_id)
            if self._monotonic() - begun >= wait.timeout.total_seconds():
                return AgentRunOutcome(AgentRunStatus.TIMED_OUT, "", None, run_id)
            self._sleep(wait.poll_interval.total_seconds())

    @staticmethod
    def _is_ref(value: str | None) -> bool:
        return (
            value is not None
            and 0 < _utf16_length(value) <= 200
            and _REF.fullmatch(value) is not None
            and ".." not in value
            and not value.endswith("/")
            and not value.endswith(".lock")
        )

    @classmethod
    def _check(cls, dispatch: AgentDispatch, wait: AgentWait) -> None:
        if dispatch is None:
            raise TypeError("dispatch")
        if wait is None:
            raise TypeError("wait")
        if dispatch.request is None:
            raise TypeError("Request")
        if dispatch.agent is None or _AGENT.fullmatch(dispatch.agent) is None:
            raise ValueError("The agent name is not lower-case letters.")
        if dispatch.request.issue <= 0 or not is_repository(dispatch.request.repository):
            raise ValueError("The request is not owner/name and a positive issue number.")
        if dispatch.thread <= 0 or (dispatch.pull_request is not None and dispatch.pull_request <= 0):
            raise ValueError("The thread and the pull request must be positive numbers.")
        if dispatch.branch is not None and not cls._is_ref(dispatch.branch):
            raise ValueError("The branch is not a plain branch name.")
        if wait.poll_interval < timedelta(0) or wait.find_attempts < 1 or wait.timeout <= timedelta(0):
            raise ValueError("The wait needs a non-negative interval, at least one attempt and a positive timeout.")

    def _dispatch(self, dispatch: AgentDispatch) -> None:
        repository = dispatch.request.repository
        arguments = [
            "workflow",
            "run",
            f"forge-{dispatch.agent}-claude.yml",
            "--repo",
            self._engine_repository,
            "--ref",
            self._engine_ref,
            "-f",
            f"target={repository}",
            "-f",
            f"issue={dispatch.request.issue}",
            "-f",
            f"thread={dispatch.thread}",
            "-f",
            f"target_repo_name={repository.split('/', 1)[1]}",
        ]
        if dispatch.pull_request is not None:
            arguments.extend(("-f", f"pr={dispatch.pull_request}"))
        if dispatch.branch is not None:
            arguments.extend(("-f", f"ref={dispatch.branch}"))
        result = self._runner.run(arguments)
        if not result.succeeded:
            raise GhFailedError("dispatch agent workflow", result)

    def _read_run(self, run_id: str) -> tuple[str, datetime | None] | None:
        result = self._runner.run(
            ("api", f"repos/{self._engine_repository}/actions/runs/{run_id}", "--jq", _READ_FILTER)
        )
        if not result.succeeded:
            return None
        parts = [part for part in re.split("[" + re.escape("".join(DOTNET_WHITESPACE)) + "]+", result.stdout) if part]
        if len(parts) != 3 or parts[0] != "completed":
            return None
        conclusion = parts[1] if parts[1] != "-" and _CONCLUSION.fullmatch(parts[1]) else ""
        try:
            if _TIME_TOKEN.fullmatch(parts[2]) is None:
                return conclusion, None
            started = datetime.strptime(parts[2], _TIME_FORMAT).replace(tzinfo=UTC)
        except ValueError:
            started = None
        return conclusion, started
