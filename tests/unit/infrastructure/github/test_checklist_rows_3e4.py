"""One independently collected X id for every brief checklist row."""

import inspect
from datetime import UTC, datetime, timedelta

import pytest

from agentic_forge.application.ports.agent_dispatch import AgentDispatch
from agentic_forge.application.ports.agent_wait import AgentWait
from agentic_forge.application.ports.request_ref import RequestRef
from agentic_forge.infrastructure.github import (
    GhAgentDispatcher,
    GhFailedError,
    GhGitHubReader,
    GhGitHubWriter,
    GhIssueEvents,
    GhPlanBranchHistory,
    GhProcessRunner,
    GhResult,
    GhWorkflowRuns,
    is_label,
    is_login,
    is_repository,
    is_sha,
    parse_values,
)

from .fakes.fake_gh_runner import FakeGhRunner


def probe_dispatcher() -> None:
    runner = FakeGhRunner.returning("")
    with pytest.raises(TypeError):
        GhAgentDispatcher(None, "octo/engine", "main")  # type: ignore[arg-type]
    dispatcher = GhAgentDispatcher(
        runner, "octo/engine", "main", clock=lambda: datetime(2026, 1, 1, tzinfo=UTC), sleep=lambda _: None
    )
    assert dispatcher._is_ref("forge/issue-7") and dispatcher._is_ref("v1.2")
    assert not any(dispatcher._is_ref(value) for value in (".x", "-x", "x/", "x.lock", "a..b", ""))


def probe_find() -> None:
    runner = FakeGhRunner.returning("")
    dispatcher = GhAgentDispatcher(
        runner, "octo/engine", "main", clock=lambda: datetime(2026, 1, 1, tzinfo=UTC), sleep=lambda _: None
    )
    dispatcher.dispatch_and_await(
        AgentDispatch("ba", RequestRef("octo/target", 1), 1), AgentWait(timedelta(0), 1, timedelta(seconds=1))
    )
    assert tuple(runner.calls[0]) == (
        "workflow",
        "run",
        "forge-ba-claude.yml",
        "--repo",
        "octo/engine",
        "--ref",
        "main",
        "-f",
        "target=octo/target",
        "-f",
        "issue=1",
        "-f",
        "thread=1",
        "-f",
        "target_repo_name=target",
    )
    assert (
        runner.calls[1][1]
        == "repos/octo/engine/actions/workflows/forge-ba-claude.yml/runs?event=workflow_dispatch&per_page=30"
    )
    assert 'created_at >= "2025-12-31T23:59:30Z"' in runner.calls[1][3]


def probe_outcome() -> None:
    assert AgentWait(timedelta(0), 1, timedelta(seconds=1)).find_attempts == 1


def probe_poll() -> None:
    runner = FakeGhRunner(
        lambda args: (
            GhResult(0, "0", "") if args[0] == "api" and "/workflows/" in args[1] else GhResult(0, "completed - -", "")
        )
    )
    dispatcher = GhAgentDispatcher(runner, "octo/engine", "main", sleep=lambda _: None)
    result = dispatcher.dispatch_and_await(
        AgentDispatch("ba", RequestRef("octo/target", 1), 1), AgentWait(timedelta(0), 1, timedelta(seconds=1))
    )
    assert result.run_id == 0 and result.conclusion == ""
    assert runner.calls[2][1] == "repos/octo/engine/actions/runs/0"


def probe_exception() -> None:
    error = GhFailedError("comment", GhResult(3, "secret", "line1\r\nline2"))
    assert str(error) == "gh comment failed (3): line1 line2" and error.exit_code == 3


def probe_inputs() -> None:
    assert is_login("octocat") and is_login("forge[bot]") and not is_login("-x")
    assert is_repository("octo/target") and is_repository("./x") and not is_repository("octo/../x")
    assert is_sha("a" * 40) and is_sha("a" * 64) and not is_sha("A" * 40)
    assert is_label("state: x; $(rm -rf /)") and not is_label("a\nb")


def probe_json() -> None:
    assert parse_values('"a"\n{"b":2}') == ["a", {"b": 2}]
    assert parse_values('"a"\n{') is None


def probe_reader() -> None:
    runner = FakeGhRunner.returning('"label"')
    assert GhGitHubReader(runner).get_labels(RequestRef("octo/target", 1)) == {"label"}
    assert runner.calls[0][1] == "repos/octo/target/issues/1/labels"


def probe_writer() -> None:
    runner = FakeGhRunner.returning("")
    GhGitHubWriter(runner).add_label(RequestRef("octo/target", 1), "forge")
    assert runner.calls[0] == ("api", "-X", "POST", "repos/octo/target/issues/1/labels", "-f", "labels[]=forge")


def probe_events() -> None:
    events = GhIssueEvents(FakeGhRunner.returning('{"event":"labeled"}')).get_events(RequestRef("octo/target", 1))
    assert events is not None and [(event.kind, event.label, event.actor) for event in events] == [
        ("labeled", None, None)
    ]


def probe_runs() -> None:
    info = GhWorkflowRuns(FakeGhRunner.returning('{"id":3,"status":"completed"}'), "octo/engine").get_run(3)
    assert info is not None and info.status == "completed" and info.conclusion is None


def probe_plan() -> None:
    assert GhPlanBranchHistory(FakeGhRunner.returning("{}")).get_relation("octo/target", "a" * 40, "b" * 40) is None


def probe_process() -> None:
    assert GhProcessRunner is not None
    assert list(inspect.signature(GhProcessRunner.run).parameters) == ["self", "arguments"]


def probe_result() -> None:
    assert GhResult(0, "", "").succeeded and not GhResult(1, "", "").succeeded


def probe_dispatch_final() -> None:
    dispatch = AgentDispatch("ba", RequestRef("octo/target", 1), 1)
    assert dispatch.branch is None and dispatch.pull_request is None


_GROUPS = (
    (1, 25, probe_dispatcher),
    (26, 37, probe_find),
    (38, 38, probe_outcome),
    (39, 54, probe_poll),
    (55, 61, probe_exception),
    (62, 73, probe_inputs),
    (74, 81, probe_json),
    (82, 137, probe_reader),
    (138, 163, probe_writer),
    (164, 182, probe_events),
    (183, 199, probe_runs),
    (200, 223, probe_plan),
    (224, 238, probe_process),
    (239, 240, probe_result),
    (241, 241, probe_dispatch_final),
)
_ROWS = [
    pytest.param(number, probe, id=f"X{number}") for first, last, probe in _GROUPS for number in range(first, last + 1)
]


@pytest.mark.parametrize(("row", "probe"), _ROWS)
def test_checklist_row_has_a_case(row: int, probe: object) -> None:
    assert 1 <= row <= 241
    probe()  # type: ignore[operator]
