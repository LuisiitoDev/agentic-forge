"""Checklist 6b, sections 1 and 2: the environment, the construction, logging and the gh process (rows B1-B28).

Row ids: `B<n>` is rule row n of the checklist. Every case runs the Python port against a fake gh, a fake clock and a
fake sleep; the few that start a process use a stand-in `gh` script on a temporary PATH."""

from __future__ import annotations

import os
import stat
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from orchestrator_fakes import (
    AGENT,
    AWAIT,
    BASE_ENV,
    BOT,
    HUMAN,
    FakeClock,
    FakeGh,
    agent,
    cm,
    go,
    human,
    plan,
    result,
)

from agentic_forge.entrypoints.orchestrate.dotnet_errors import Win32Exception
from agentic_forge.entrypoints.orchestrate.forge_error import ForgeError
from agentic_forge.entrypoints.orchestrate.gh_call import GhCall, ProcessResult, start_process
from agentic_forge.entrypoints.orchestrate.orchestrator import Orchestrator, run

P7 = [{"number": 7}]
T = "2026-11-18T10:00:00Z"


def build(hub: FakeGh, clock: FakeClock | None = None, **env: str) -> Orchestrator:
    clock = FakeClock() if clock is None else clock
    return Orchestrator(
        {**BASE_ENV, **env},
        process=hub,
        monotonic=clock.monotonic,
        sleep=clock.sleep,
        utc_now=clock.utc_now,
    )


def approval_hub(**more: Any) -> FakeGh:
    state: dict[str, Any] = {
        "labels": ["forge", "spec-review", "ready-for-dev"],
        "pulls": P7,
        "comments": [cm(plan("src/a.cs"), T)],
    }
    state.update(more)
    return FakeGh(**state)


# ---------------------------------------------------------------- section 1: environment and construction
def test_b1_run_takes_one_snapshot_of_the_process_environment(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    hub = FakeGh()
    monkeypatch.setattr(os, "environ", {**BASE_ENV, "FORGE_KIND": "bogus", "EXTRA": "kept"})
    assert run(None, process=hub) == 1
    assert capsys.readouterr().err == "[forge] unknown kind bogus\n"
    # the snapshot is what a child gets later: build one and ask for a call
    orchestrator = Orchestrator(dict(os.environ), process=hub)
    orchestrator.tgt("api", "repos/o/r/issues/12/labels")
    assert hub.calls[0].env["EXTRA"] == "kept"


def test_b2_env_falls_back_only_when_the_key_is_absent() -> None:
    orchestrator = build(FakeGh(), FORGE_AWAIT="", FORGE_NOW="")
    assert orchestrator.env_get("FORGE_AWAIT", "0") == ""
    assert orchestrator.env_get("MISSING", "0") == "0"
    assert orchestrator.env_get("MISSING") == ""


@pytest.mark.parametrize(
    "missing",
    [pytest.param(key, id=f"B3-{key}") for key in BASE_ENV],
)
def test_b3_a_missing_required_variable_exits_1_before_any_gh_call(
    missing: str, capsys: pytest.CaptureFixture[str]
) -> None:
    hub = FakeGh()
    env = {k: v for k, v in BASE_ENV.items() if k != missing}
    assert run(env, process=hub) == 1
    assert capsys.readouterr().err == f"[forge] error: KeyNotFoundException: missing environment variable {missing}\n"
    assert not hub.gh_called()


def test_b3_required_variables_are_read_in_order_and_empty_values_are_accepted(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert run({}, process=FakeGh()) == 1
    assert "missing environment variable TARGET\n" in capsys.readouterr().err
    empty = {key: "" for key in BASE_ENV}
    assert run({**empty, "FORGE_KIND": "x"}, process=FakeGh()) == 1
    assert capsys.readouterr().err == "[forge] unknown kind x\n"


def test_b4_an_empty_bot_login_trusts_comments_without_a_user(capsys: pytest.CaptureFixture[str]) -> None:
    userless = [cm(result("ba", "complete"), T, user=None)]
    trusted = agent("ba", FakeGh(labels=["forge"], comments=userless), capsys, FORGE_BOT_LOGIN="")
    assert trusted.hub.dispatched() == ["forge-planner-claude.yml"]
    refused = agent("ba", FakeGh(labels=["forge"], comments=userless), capsys, FORGE_BOT_LOGIN=BOT)
    assert refused.hub.dispatched() == []
    assert "blocked" in refused.hub.label_set()


@pytest.mark.parametrize("kind", [pytest.param("", id="B5-empty"), pytest.param("x", id="B5-x")])
def test_b5_an_unknown_kind_logs_and_exits_1_without_gh(kind: str, capsys: pytest.CaptureFixture[str]) -> None:
    outcome = go(FakeGh(), capsys, FORGE_KIND=kind)
    assert (outcome.code, outcome.err) == (1, f"[forge] unknown kind {kind}\n")
    assert not outcome.hub.gh_called()


@pytest.mark.parametrize(
    ("value", "allowed"),
    [
        pytest.param("true", True, id="B6-true"),
        pytest.param("TRUE", False, id="B6-upper"),
        pytest.param("1", False, id="B6-one"),
        pytest.param("", False, id="B6-empty"),
    ],
)
def test_b6_self_approval_only_for_the_exact_word_true(
    value: str, allowed: bool, capsys: pytest.CaptureFixture[str]
) -> None:
    outcome = human("ready-for-dev", approval_hub(requester="alice"), capsys, FORGE_ALLOW_SELF_APPROVAL=value)
    assert outcome.hub.dispatched() == (["forge-coder-claude.yml"] if allowed else [])
    assert any("You opened this request" in p for p in outcome.hub.posted) is (not allowed)


def test_b7_an_empty_sensitive_list_switches_every_sensitive_check_off(capsys: pytest.CaptureFixture[str]) -> None:
    hub = approval_hub(comments=[cm(plan("infra/main.bicep"), T)], role="read", files=["infra/main.bicep"])
    outcome = human("ready-for-dev", hub, capsys, FORGE_SENSITIVE_PATHS="")
    assert outcome.hub.dispatched() == ["forge-coder-claude.yml"]
    assert not any(".role_name" in a for a in hub.argv())  # no approver role was asked for
    review = FakeGh(
        labels=["forge"],
        pulls=P7,
        files=["src/auth/x.cs"],
        comments=[cm(plan("src/"), "2026-11-18T08:00:00Z"), cm(result("coder", "ready-for-review"), T)],
    )
    assert agent("coder", review, capsys, FORGE_SENSITIVE_PATHS="").hub.dispatched() == ["forge-reviewer-claude.yml"]


def test_b8_event_fields_default_to_empty() -> None:
    orchestrator = build(FakeGh())
    assert (orchestrator.kind, orchestrator.p_event, orchestrator.p_action) == ("", "", "")
    assert (orchestrator.p_sender, orchestrator.p_label, orchestrator.agent) == ("", "", "")
    assert (orchestrator.conclusion, orchestrator.run_started_at, orchestrator.sensitive) == ("", "", "")
    assert orchestrator.allow_self_approval is False
    full = build(
        FakeGh(), **HUMAN, P_LABEL="forge", **{k: v for k, v in AGENT.items() if k != "FORGE_KIND"}, AGENT="ba"
    )
    assert (full.p_event, full.p_action, full.p_sender, full.p_label) == ("issues", "labeled", "alice", "forge")
    assert (full.agent, full.conclusion, full.run_started_at) == ("ba", "success", "2026-11-18T09:00:00Z")


@pytest.mark.parametrize(
    ("stages", "waited", "want"),
    [
        pytest.param("12", "1000", (12, 1000), id="B9-numbers"),
        pytest.param("x", "-1", (0, 0), id="B9-malformed"),
        pytest.param("", "", (0, 0), id="B9-empty"),
        pytest.param("99999999999999999999", "5", (9_223_372_036_854_775_807, 5), id="B9-saturates"),
    ],
)
def test_b9_stages_and_waited_are_read_with_count(stages: str, waited: str, want: tuple[int, int]) -> None:
    orchestrator = build(FakeGh(), P_STAGES=stages, P_WAITED=waited)
    assert (orchestrator.stages_done, orchestrator.waited) == want


def test_b10_the_resume_inputs_are_read_only_by_resume(capsys: pytest.CaptureFixture[str]) -> None:
    ignored = human("forge", FakeGh(labels=["forge"]), capsys, P_AGENT="infra", P_SINCE="never")
    assert ignored.hub.dispatched() == ["forge-ba-claude.yml"]
    bad = go(FakeGh(), capsys, FORGE_KIND="resume", P_AGENT="infra", P_SINCE="2026-11-18T08:59:50Z")
    assert (bad.code, bad.err) == (0, "[forge] bad resume inputs\n")
    assert not bad.hub.gh_called()


@pytest.mark.parametrize(
    "value", [pytest.param("0", id="B11-zero"), pytest.param("true", id="B11-true"), pytest.param("", id="B11-empty")]
)
def test_b11_the_wait_is_on_only_for_exactly_1(value: str, capsys: pytest.CaptureFixture[str]) -> None:
    off = human("forge", FakeGh(labels=["forge"]), capsys, FORGE_AWAIT=value, FORGE_NOW="2026-11-18T08:59:50Z")
    assert off.hub.dispatched() == ["forge-ba-claude.yml"]
    assert not any("/actions/" in a[1] for a in off.hub.argv() if a[0] == "api")
    on = human("forge", FakeGh(labels=["forge"]), capsys, **{**AWAIT, "FORGE_AWAIT": "1"})
    assert any("/actions/workflows/" in a[1] for a in on.hub.argv() if a[0] == "api")


def test_b12_an_unreadable_interval_fails_after_the_dispatch(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = human("forge", FakeGh(labels=["forge"]), capsys, **{**AWAIT, "AWAIT_INTERVAL": "soon"})
    assert outcome.hub.dispatched() == ["forge-ba-claude.yml"]
    assert outcome.code == 1
    assert outcome.err.endswith(
        "[forge] error: FormatException: The input string 'soon' was not in a correct format.\n"
    )
    assert outcome.hub.posted == []


def test_b13_zero_find_tries_means_the_run_never_started(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = human("forge", FakeGh(labels=["forge"]), capsys, **{**AWAIT, "AWAIT_FIND_TRIES": "0"})
    assert not any("/actions/" in a[1] for a in outcome.hub.argv() if a[0] == "api")
    assert "blocked" in outcome.hub.label_set()
    assert "did not start" in outcome.hub.posted[0]


def test_b14_await_max_is_read_at_each_poll_and_shown_raw(capsys: pytest.CaptureFixture[str]) -> None:
    runs = {
        "forge-ba-claude.yml": [
            {"id": 101, "display_title": "forge-ba-claude o/r#12", "created_at": "2026-11-18T09:00:05Z"}
        ]
    }
    hub = FakeGh(labels=["forge"], runs=runs, run_info={"101": {"status": "queued"}})
    outcome = human("forge", hub, capsys, **{**AWAIT, "AWAIT_MAX": "+7", "AWAIT_INTERVAL": "7"})
    assert outcome.hub.dispatched() == ["forge-ba-claude.yml"]
    assert "The `ba` run did not finish within +7 seconds." in outcome.hub.posted[0]
    assert outcome.clock.sleeps == [7]


def test_b14_the_default_is_5400(capsys: pytest.CaptureFixture[str]) -> None:
    runs = {
        "forge-ba-claude.yml": [
            {"id": 101, "display_title": "forge-ba-claude o/r#12", "created_at": "2026-11-18T09:00:05Z"}
        ]
    }
    outcome = go(
        FakeGh(labels=["forge"], runs=runs, run_info={"101": {"status": "queued"}}),
        capsys,
        FORGE_KIND="resume",
        P_AGENT="ba",
        P_SINCE="2026-11-18T08:59:50Z",
        P_WAITED="5400",
        FORGE_AWAIT="1",
        AWAIT_INTERVAL="0",
        FORGE_NOW="2026-11-18T08:59:50Z",
    )
    assert outcome.code == 0
    assert "did not finish within 5400 seconds." in outcome.hub.posted[0]


def test_b15_the_stage_limit_is_read_once_at_the_start_of_drive(capsys: pytest.CaptureFixture[str]) -> None:
    bad = human("forge", FakeGh(labels=["forge"]), capsys, **{**AWAIT, "FORGE_MAX_STAGES": "many"})
    assert bad.code == 1 and "FormatException" in bad.err
    assert bad.hub.dispatched() == ["forge-ba-claude.yml"]
    default = human("forge", FakeGh(labels=["forge"]), capsys, **{**AWAIT, "P_STAGES": "12"})
    assert "too many stages in one orchestration (limit 12)" in default.hub.posted[0]
    one = human("forge", FakeGh(labels=["forge"]), capsys, **{**AWAIT, "FORGE_MAX_STAGES": "1", "P_STAGES": "1"})
    assert "(limit 1)" in one.hub.posted[0]


def test_b16_the_token_budget_defaults_to_3300_seconds_from_the_construction(
    capsys: pytest.CaptureFixture[str],
) -> None:
    runs = {
        "forge-ba-claude.yml": [
            {"id": 101, "display_title": "forge-ba-claude o/r#12", "created_at": "2026-11-18T09:00:05Z"}
        ]
    }
    hub = FakeGh(labels=["forge"], runs=runs, run_info={"101": {"status": "in_progress"}})
    outcome = human(
        "forge", hub, capsys, **{**AWAIT, "AWAIT_INTERVAL": "1000", "AWAIT_MAX": "100000", "FORGE_TOKEN_BUDGET": ""}
    )
    assert outcome.clock.sleeps == [1000.0] * 4  # polls at 0, 1000, 2000, 3000 s; 4000 >= 3300 hands off
    assert outcome.hub.dispatched() == ["forge-ba-claude.yml", "forge-orchestrator.yml"]


def test_b17_forge_now_is_stored_raw_on_dispatch_and_the_clock_is_used_when_empty() -> None:
    clock = FakeClock()
    orchestrator = build(FakeGh(labels=["forge"]), clock, FORGE_NOW="not a time")
    orchestrator.dispatch("forge-ba", "12")
    assert orchestrator.pending_since == "not a time"
    other = build(FakeGh(labels=["forge"]), clock, FORGE_NOW="")
    other.dispatch("forge-ba", "12")
    assert (other.pending_agent, other.pending_since) == ("ba", "2026-11-18T09:00:00Z")


def test_b18_an_invalid_forge_now_on_resume_is_a_format_exception(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = go(FakeGh(), capsys, FORGE_KIND="resume", P_AGENT="ba", P_SINCE="2026-11-18T08:59:50Z", FORGE_NOW="soon")
    assert (outcome.code, outcome.err) == (1, "[forge] error: FormatException: FORGE_NOW is not a time: soon\n")


def test_b19_the_engine_repo_and_ref_are_the_dispatch_side(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = human("forge", FakeGh(labels=["forge"]), capsys, ENGINE_REPO="eng/other", ENGINE_REF="refs/x")
    args = outcome.hub.dispatches[0]
    assert args[args.index("--repo") + 1] == "eng/other"
    assert args[args.index("--ref") + 1] == "refs/x"
    fields = outcome.hub.fields_of()
    assert (fields["target"], fields["issue"]) == ("o/r", "12")


# ---------------------------------------------------------------- section 2: the gh process
def _stand_in_gh(directory: Path, body: str) -> None:
    script = directory / "gh"
    script.write_text(f"#!{sys.executable}\n{body}", encoding="utf-8")
    script.chmod(script.stat().st_mode | stat.S_IXUSR)


def test_b20_arguments_are_passed_one_by_one(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(labels=["forge"])
    outcome = human("forge", hub, capsys)
    assert outcome.hub.calls[0].args == ("api", "repos/o/r/issues/12/labels", "--paginate", "--jq", ".[].name")
    odd = build(hub)
    odd.remove_label("a b$(x)&y")
    assert hub.calls[-1].args == ("api", "-X", "DELETE", "repos/o/r/issues/12/labels/a%20b%24%28x%29%26y")


def test_b20_the_real_process_gets_the_argv_without_a_shell(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _stand_in_gh(tmp_path, "import sys, json\nprint(json.dumps(sys.argv[1:]))\n")
    monkeypatch.setenv("PATH", str(tmp_path))
    result = start_process(["gh", "api", "a b", "$(x)", ";"], {"GH_TOKEN": "t"})
    assert result == ProcessResult(0, '["api", "a b", "$(x)", ";"]\n', "")


def test_b21_the_child_environment_is_the_snapshot_plus_gh_token(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(labels=["forge"])
    outcome = human("forge", hub, capsys, GH_TOKEN="from the environment", SOMETHING="1")
    expected = {**BASE_ENV, **HUMAN, "P_LABEL": "forge", "GH_TOKEN": "x", "SOMETHING": "1"}
    for call in outcome.hub.calls:
        assert call.env == {**expected, "GH_TOKEN": call.token}
    tokens = {call.args[0]: call.token for call in outcome.hub.calls}
    assert tokens == {"api": "target-token", "workflow": "engine-token"}


def test_b22_stdin_is_not_redirected(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _stand_in_gh(tmp_path, "pass\n")
    monkeypatch.setenv("PATH", str(tmp_path))
    seen: dict[str, Any] = {}
    real = subprocess.run

    def spy(*args: Any, **kwargs: Any) -> Any:
        seen.update(kwargs)
        return real(*args, **kwargs)

    monkeypatch.setattr(subprocess, "run", spy)
    start_process(["gh"], {})
    assert seen["stdin"] is None
    assert seen["env"] == {}


def test_b23_a_successful_call_returns_stdout_untrimmed() -> None:
    call = GhCall({}, lambda argv, env: ProcessResult(0, "  42 \r\n\n", "warning"))
    assert call("t", ["api", "x"]) == "  42 \r\n\n"


@pytest.mark.parametrize(
    ("args", "message"),
    [
        pytest.param(["api", "repos/o/r"], "gh api repos/o/r failed (1): boom: failed", id="B24-two-words"),
        pytest.param(
            ["workflow", "run", "x.yml", "--repo", "r"], "gh workflow run failed (1): boom: failed", id="B24-first-two"
        ),
        pytest.param(["version"], "gh version failed (1): boom: failed", id="B24-one"),
    ],
)
def test_b24_a_failed_checked_call_is_a_forge_error(args: list[str], message: str) -> None:
    call = GhCall({}, lambda argv, env: ProcessResult(1, "out", "  boom: failed \n"))
    with pytest.raises(ForgeError) as error:
        call("t", args)
    assert str(error.value) == message


def test_b24_a_forge_error_ends_the_run_with_exit_1_and_posts_nothing(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(labels=["forge"], fail=[lambda args: "labels" in args[1] and "--paginate" in args])
    outcome = human("forge", hub, capsys)
    assert outcome.code == 1
    assert outcome.err.endswith(
        "[forge] error: ForgeError: gh api repos/o/r/issues/12/labels failed (1): boom: failed\n"
    )
    assert hub.posted == [] and hub.dispatches == []


def test_b25_an_unchecked_failure_gives_empty_output() -> None:
    call = GhCall({}, lambda argv, env: ProcessResult(3, "partial", "bad"))
    assert call("t", ["api", "x"], check=False) == ""


def test_b26_a_missing_gh_is_a_win32_exception(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(Win32Exception):
        start_process(["gh", "api"], {})
    monkeypatch.setattr(os, "environ", {"PATH": str(tmp_path)})
    assert run({**BASE_ENV, **HUMAN, "P_LABEL": "forge"}) == 1
    err = capsys.readouterr().err
    assert err.startswith("[forge] error: Win32Exception: An error occurred trying to start process 'gh'")


def test_b26_a_non_executable_gh_is_a_win32_exception(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    script = tmp_path / "gh"
    script.write_bytes(b"\x00\x01 not a program")
    script.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(Win32Exception):
        start_process(["gh"], {})


def test_b27_stderr_appears_only_in_the_forge_error_text(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(labels=["forge", "blocked"], fail=[lambda args: "DELETE" in args])
    outcome = human("retry", hub, capsys, P_LABEL="retry")
    assert "boom" not in outcome.err
    assert all("boom" not in post for post in hub.posted)


def test_b28_both_streams_are_read_without_a_deadlock(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    body = (
        "import sys\n"
        "sys.stdout.buffer.write(b'o' * 3_000_000)\nsys.stderr.buffer.write(b'e' * 3_000_000)\n"
        "sys.stdout.buffer.write(b'\\r\\n\\xc3\\xa9\\n')\n"
        "sys.exit(0)\n"
    )
    _stand_in_gh(tmp_path, body)
    monkeypatch.setenv("PATH", str(tmp_path))
    got = start_process(["gh"], {})
    assert got.exit_code == 0
    assert len(got.stdout) == 3_000_000 + 4 and got.stdout.endswith("\r\né\n")
    assert len(got.stderr) == 3_000_000


def test_b28_output_is_utf8_with_replacement_and_no_byte_order_mark(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    body = "import sys\nsys.stdout.buffer.write(b'\\xef\\xbb\\xbfa\\xffb')\nsys.stderr.buffer.write(b'x\\xc3\\xa9')\nsys.exit(7)\n"  # noqa: E501
    _stand_in_gh(tmp_path, body)
    monkeypatch.setenv("PATH", str(tmp_path))
    assert start_process(["gh"], {}) == ProcessResult(7, "a�b", "xé")


def test_b28_a_signalled_child_exits_128_plus_the_signal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _stand_in_gh(tmp_path, "import os, signal\nos.kill(os.getpid(), signal.SIGTERM)\n")
    monkeypatch.setenv("PATH", str(tmp_path))
    assert start_process(["gh"], {}).exit_code == 143
