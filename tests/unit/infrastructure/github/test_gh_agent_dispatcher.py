"""Translated cases from GhAgentDispatcherTests.cs."""

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

import pytest

from agentic_forge.application.ports.agent_dispatch import AgentDispatch
from agentic_forge.application.ports.agent_run_status import AgentRunStatus
from agentic_forge.application.ports.agent_wait import AgentWait
from agentic_forge.application.ports.request_ref import RequestRef
from agentic_forge.infrastructure.github.gh_agent_dispatcher import GhAgentDispatcher
from agentic_forge.infrastructure.github.gh_failed_error import GhFailedError
from agentic_forge.infrastructure.github.gh_result import GhResult

from .fakes.fake_gh_runner import FakeGhRunner

NOW = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
QUICK = AgentWait(timedelta(milliseconds=1), 3, timedelta(seconds=5))
BA = AgentDispatch("ba", RequestRef("octo/target", 7), 7)


class FakeTime:
    def __init__(self) -> None:
        self.elapsed = 0.0
        self.sleeps: list[float] = []

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.elapsed += seconds


def make(runner: FakeGhRunner, timer: FakeTime | None = None) -> GhAgentDispatcher:
    clock = timer or FakeTime()
    return GhAgentDispatcher(
        runner, "octo/engine", "main", clock=lambda: NOW, monotonic=lambda: clock.elapsed, sleep=clock.sleep
    )


def test_dispatch_argv_and_awaited_run() -> None:
    polls = 0

    def answer(args: Sequence[str]) -> GhResult:
        nonlocal polls
        if args[0] == "workflow":
            return GhResult(0, "ignored", "")
        if "/workflows/" in args[1]:
            return GhResult(0, "123\n", "")
        polls += 1
        return GhResult(0, "in_progress - -" if polls == 1 else "completed success 2026-01-02T03:04:05Z", "")

    runner = FakeGhRunner(answer)
    outcome = make(runner).dispatch_and_await(
        AgentDispatch("coder", RequestRef("octo/target", 7), 9, 9, "forge/issue-7"), QUICK
    )
    assert outcome.status is AgentRunStatus.COMPLETED and outcome.conclusion == "success" and outcome.run_id == 123
    assert outcome.started_at == NOW
    assert tuple(runner.calls[0]) == (
        "workflow",
        "run",
        "forge-coder-claude.yml",
        "--repo",
        "octo/engine",
        "--ref",
        "main",
        "-f",
        "target=octo/target",
        "-f",
        "issue=7",
        "-f",
        "thread=9",
        "-f",
        "target_repo_name=target",
        "-f",
        "pr=9",
        "-f",
        "ref=forge/issue-7",
    )
    assert runner.calls[-1][1] == "repos/octo/engine/actions/runs/123"


def test_find_title_and_margin_filter() -> None:
    runner = FakeGhRunner(
        lambda a: (
            GhResult(0, "5", "") if a[0] == "api" and "/workflows/" in a[1] else GhResult(0, "completed failure -", "")
        )
    )
    assert make(runner).dispatch_and_await(BA, QUICK).conclusion == "failure"
    find = runner.calls[1]
    assert find[1] == "repos/octo/engine/actions/workflows/forge-ba-claude.yml/runs?event=workflow_dispatch&per_page=30"
    assert (
        find[3]
        == '[.workflow_runs[] | select(.display_title == "forge-ba-claude octo/target#7" and .created_at >= "2026-01-02T03:03:35Z")] | sort_by(.created_at) | last | .id // empty'  # noqa: E501 (verbatim C# literal)
    )


def test_not_started_calls_find_attempt_count_and_delays_last() -> None:
    timer = FakeTime()
    runner = FakeGhRunner.returning("")
    outcome = make(runner, timer).dispatch_and_await(BA, QUICK)
    assert outcome.status is AgentRunStatus.NOT_STARTED and outcome.run_id is None
    assert len([call for call in runner.calls if "/workflows/" in call[1]]) == 3
    assert timer.sleeps == [0.001, 0.001, 0.001]


def test_timeout_after_run_read() -> None:
    timer = FakeTime()
    runner = FakeGhRunner(
        lambda a: (
            GhResult(0, "5", "") if a[0] == "api" and "/workflows/" in a[1] else GhResult(0, "in_progress - -", "")
        )
    )
    outcome = make(runner, timer).dispatch_and_await(
        BA, AgentWait(timedelta(milliseconds=5), 2, timedelta(milliseconds=10))
    )
    assert outcome.status is AgentRunStatus.TIMED_OUT and outcome.run_id == 5
    assert len(runner.calls) == 5


def test_failed_poll_and_malformed_completion_fields() -> None:
    polls = 0

    def answer(args: Sequence[str]) -> GhResult:
        nonlocal polls
        if args[0] == "api" and "/workflows/" in args[1]:
            return GhResult(0, "5", "")
        if args[0] == "workflow":
            return GhResult(0, "", "")
        polls += 1
        return [GhResult(1, "", "HTTP 502"), GhResult(0, "completed", ""), GhResult(0, "completed $(x) -", "")][
            polls - 1
        ]

    outcome = make(FakeGhRunner(answer)).dispatch_and_await(BA, QUICK)
    assert outcome.status is AgentRunStatus.COMPLETED and outcome.conclusion == "" and outcome.started_at is None


@pytest.mark.parametrize("found", ["../../x", "", "abc", "1" * 21])
def test_bad_run_id_never_used_in_path(found: str) -> None:
    runner = FakeGhRunner(
        lambda a: GhResult(0, found, "") if a[0] == "api" and "/workflows/" in a[1] else GhResult(0, "", "")
    )
    result = make(runner).dispatch_and_await(BA, AgentWait(timedelta(0), 1, timedelta(seconds=1)))
    assert result.status is AgentRunStatus.NOT_STARTED
    assert not any("/runs/" in call[1] for call in runner.calls if call[0] == "api")


def test_failed_dispatch_message_and_no_poll() -> None:
    runner = FakeGhRunner.failing("e" * 1000)
    with pytest.raises(GhFailedError) as caught:
        make(runner).dispatch_and_await(BA, QUICK)
    assert len(str(caught.value)) < 400 and "octo/target" not in str(caught.value)
    assert len(runner.calls) == 1


@pytest.mark.parametrize("agent", ["Ba", "ba/../x", ""])
def test_invalid_agent_fails_before_call(agent: str) -> None:
    runner = FakeGhRunner.returning("")
    with pytest.raises(ValueError):
        make(runner).dispatch_and_await(AgentDispatch(agent, BA.request, 7), QUICK)
    assert not runner.calls


def test_invalid_dispatch_values_fail_in_order_without_gh() -> None:
    runner = FakeGhRunner.returning("")
    dispatcher = make(runner)
    cases = [
        AgentDispatch("ba", RequestRef("octo/../x", 7), 7),
        AgentDispatch("ba", RequestRef("octo/t", 0), 7),
        AgentDispatch("ba", BA.request, 0),
        AgentDispatch("ba", BA.request, 7, 0),
        AgentDispatch("ba", BA.request, 7, branch="--evil"),
    ]
    for dispatch in cases:
        with pytest.raises(ValueError):
            dispatcher.dispatch_and_await(dispatch, QUICK)
    for wait in [
        AgentWait(timedelta(milliseconds=-1), 1, timedelta(seconds=1)),
        AgentWait(timedelta(0), 0, timedelta(seconds=1)),
        AgentWait(timedelta(0), 1, timedelta(0)),
    ]:
        with pytest.raises(ValueError):
            dispatcher.dispatch_and_await(BA, wait)
    assert not runner.calls


@pytest.mark.parametrize("repo,ref", [("octo", "main"), ("octo/engine", "-x"), ("octo/engine", "a..b")])
def test_invalid_engine_settings(repo: str, ref: str) -> None:
    with pytest.raises(ValueError):
        GhAgentDispatcher(FakeGhRunner.returning(""), repo, ref)


def test_startup_exception_and_clock_sleep_injection() -> None:
    runner = FakeGhRunner(lambda _: (_ for _ in ()).throw(RuntimeError("startup")))
    with pytest.raises(RuntimeError):
        make(runner).dispatch_and_await(BA, QUICK)


def test_interrupted_find_and_sleep_propagate() -> None:
    def cancelled(_: Sequence[str]) -> GhResult:
        raise InterruptedError()

    find_runner = FakeGhRunner(cancelled)
    with pytest.raises(InterruptedError):
        make(find_runner).dispatch_and_await(BA, QUICK)
    runner = FakeGhRunner.returning("")
    timer = FakeTime()
    timer.sleep = lambda _: (_ for _ in ()).throw(InterruptedError())
    with pytest.raises(InterruptedError):
        make(runner, timer).dispatch_and_await(BA, QUICK)


def test_dispatch_without_optional_pr_or_branch_omits_fields() -> None:
    runner = FakeGhRunner.returning("")
    make(runner).dispatch_and_await(BA, AgentWait(timedelta(0), 1, timedelta(seconds=1)))
    arguments = tuple(runner.calls[0])
    assert arguments[-1] == "target_repo_name=target"
    assert "pr=" not in " ".join(arguments) and "ref=" not in " ".join(arguments)
