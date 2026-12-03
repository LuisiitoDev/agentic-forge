"""Translated cases from GhWorkflowRunsTests.cs."""

import json

import pytest

from agentic_forge.infrastructure.github.gh_workflow_runs import GhWorkflowRuns

from .fakes.fake_gh_runner import FakeGhRunner


def test_run_info_and_exact_call() -> None:
    runner = FakeGhRunner.returning(
        '{"id":42,"status":"in_progress","conclusion":null,"run_started_at":"2026-01-02T03:04:05Z","name":"x"}'
    )
    assert GhWorkflowRuns(runner, "octo/engine").get_run(42).run_started_at == "2026-01-02T03:04:05Z"  # type: ignore[union-attr]
    assert runner.calls == [("api", "repos/octo/engine/actions/runs/42")]


def test_completed_run_keeps_raw_timestamp_and_conclusion() -> None:
    info = GhWorkflowRuns(
        FakeGhRunner.returning(
            '{"id":42,"status":"completed","conclusion":"timed_out","run_started_at":"2026-01-02T03:04:05.123+00:00"}'
        ),
        "octo/engine",
    ).get_run(42)
    assert info is not None and (info.status, info.conclusion, info.run_started_at) == (
        "completed",
        "timed_out",
        "2026-01-02T03:04:05.123+00:00",
    )


def test_missing_start_time() -> None:
    info = GhWorkflowRuns(FakeGhRunner.returning('{"id":1,"status":"queued"}'), "octo/engine").get_run(1)
    assert info is not None and info.run_started_at is None and info.conclusion is None


@pytest.mark.parametrize(
    "output",
    [
        "",
        "not json",
        "[]",
        '"text"',
        '{"id":"42","status":"completed"}',
        '{"status":"completed"}',
        '{"id":42,"status":"completed"} {"id":42}',
        '{"id":42,',
    ],
)
def test_malformed_output(output: str) -> None:
    assert GhWorkflowRuns(FakeGhRunner.returning(output), "octo/engine").get_run(42) is None


def test_failure_startup_and_wrong_id() -> None:
    assert (
        GhWorkflowRuns(FakeGhRunner.failing(stdout='{"id":42,"status":"completed"}'), "octo/engine").get_run(42) is None
    )
    assert (
        GhWorkflowRuns(FakeGhRunner(lambda _: (_ for _ in ()).throw(RuntimeError("no gh"))), "octo/engine").get_run(42)
        is None
    )
    assert GhWorkflowRuns(FakeGhRunner.returning('{"id":43,"status":"completed"}'), "octo/engine").get_run(42) is None


def test_odd_strings_dropped() -> None:
    info = GhWorkflowRuns(
        FakeGhRunner.returning(
            '{"id":42,"status":"Completed!","conclusion":"success; rm -rf","run_started_at":"yesterday"}'
        ),
        "octo/engine",
    ).get_run(42)
    assert info is not None and (info.status, info.conclusion, info.run_started_at) == ("", None, None)


@pytest.mark.parametrize(
    "started", ["2026-01-02", "2026-01-02T03:04:05", "2026-01-02T03:04:05Z\n", "", "2026-01-02T03:04:05.12345678Z"]
)
def test_start_time_requires_exact_instant(started: str) -> None:
    payload = json.dumps({"id": 42, "status": "completed", "run_started_at": started})
    info = GhWorkflowRuns(FakeGhRunner.returning(payload), "octo/engine").get_run(42)
    assert info is not None and info.run_started_at is None


@pytest.mark.parametrize("run_id", [0, -5])
def test_nonpositive_id_rejected(run_id: int) -> None:
    with pytest.raises(ValueError, match="positive"):
        GhWorkflowRuns(FakeGhRunner.returning("{}"), "octo/engine").get_run(run_id)


@pytest.mark.parametrize("repo", ["", "octo", "octo/../engine", "octo/engine/extra"])
def test_invalid_engine_repository(repo: str) -> None:
    with pytest.raises(ValueError):
        GhWorkflowRuns(FakeGhRunner.returning("{}"), repo)


def test_cancellation_propagates() -> None:
    runner = FakeGhRunner(lambda _: (_ for _ in ()).throw(InterruptedError()))
    with pytest.raises(InterruptedError):
        GhWorkflowRuns(runner, "octo/engine").get_run(42)
