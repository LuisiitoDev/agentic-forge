"""Checklist 6b, sections 12 and 13: waiting for the agent runs, Main and Run (rows B154-B189)."""

from __future__ import annotations

import math
from typing import Any

import pytest
from orchestrator_fakes import (
    AWAIT,
    BASE_ENV,
    BOT,
    FakeClock,
    FakeGh,
    agent,
    chain,
    cm,
    go,
    human,
    plan,
    result,
    run_json,
    title,
)

from agentic_forge.entrypoints.orchestrate.dotnet_errors import (
    ArgumentOutOfRangeException,
    FormatException,
    InvalidOperationException,
    IOException,
    OverflowException,
    Win32Exception,
)
from agentic_forge.entrypoints.orchestrate.dotnet_parse import parse_double
from agentic_forge.entrypoints.orchestrate.orchestrator import Orchestrator, run

P7 = [{"number": 7}]
T = "2026-11-18T10:00:00Z"
SINCE = "2026-11-18T08:59:50Z"


def orch(hub: FakeGh, clock: FakeClock | None = None, **env: str) -> Orchestrator:
    clock = FakeClock() if clock is None else clock
    return Orchestrator(
        {**BASE_ENV, **env}, process=hub, monotonic=clock.monotonic, sleep=clock.sleep, utc_now=clock.utc_now
    )


def start(hub: FakeGh, capsys: pytest.CaptureFixture[str], **more: str) -> Any:
    """A human start of the request, with the wait on and every wait short."""
    return human("forge", hub, capsys, **{**AWAIT, **more})


def queued(hub: FakeGh | None = None, **more: Any) -> FakeGh:
    """A hub where the BA run (101) is found and still queued."""
    state: dict[str, Any] = {
        "labels": ["forge"],
        "runs": {"forge-ba-claude.yml": [run_json(101, title("ba"), "2026-11-18T09:00:05Z")]},
        "run_info": {"101": {"status": "queued"}},
    }
    state.update(more)
    return FakeGh(**state)


# ---------------------------------------------------------------- find_run
@pytest.mark.parametrize(
    ("target", "issue", "name"),
    [
        pytest.param('o/r"x', "12", "ba", id="B154-target-quote"),
        pytest.param("o", "12", "ba", id="B154-target-no-slash"),
        pytest.param("o/r/x", "12", "ba", id="B154-target-two-slashes"),
        pytest.param("o/r\n", "12", "ba", id="B154-target-newline"),
        pytest.param("o/r", "12a", "ba", id="B154-issue-letters"),
        pytest.param("o/r", "", "ba", id="B154-issue-empty"),
        pytest.param("o/r", "12\n", "ba", id="B154-issue-newline"),
        pytest.param("o/r", "١٢", "ba", id="B154-issue-arabic-digits"),
        pytest.param("o/r", "12", "BA", id="B154-agent-upper"),
        pytest.param("o/r", "12", "ba1", id="B154-agent-digit"),
        pytest.param("o/r", "12", "", id="B154-agent-empty"),
    ],
)
def test_b154_find_run_refuses_unvalidated_names_without_a_gh_call(target: str, issue: str, name: str) -> None:
    hub = FakeGh()
    assert orch(hub, TARGET=target, ISSUE=issue).find_run(name, SINCE) == ""
    assert hub.calls == []


@pytest.mark.parametrize(
    "since",
    [
        pytest.param("2026-11-18 08:59:00", id="B155-space"),
        pytest.param("", id="B155-empty"),
        pytest.param("2026-11-18T08:59:00", id="B155-no-z"),
        pytest.param("2026-02-30T00:00:00Z", id="B155-no-such-day"),
    ],
)
def test_b155_find_run_needs_a_valid_since(since: str) -> None:
    hub = FakeGh()
    assert orch(hub).find_run("ba", since) == ""
    assert hub.calls == []


def test_b156_the_margin_is_thirty_seconds_before_since() -> None:
    runs = {
        "forge-ba-claude.yml": [
            run_json(1, title("ba"), "2026-11-18T08:59:39Z"),
            run_json(2, title("ba"), "2026-11-18T08:59:40Z"),
        ]
    }
    hub = FakeGh(runs=runs)
    assert orch(hub).find_run("ba", "2026-11-18T09:00:10Z") == "2"
    assert 'and .created_at >= "2026-11-18T08:59:40Z")]' in hub.calls[0].args[3]


def test_b157_only_the_newest_thirty_runs_are_asked_for_and_the_token_is_the_engines() -> None:
    hub = FakeGh()
    orch(hub).find_run("planner", SINCE)
    args = hub.calls[0].args
    assert (
        args[1] == "repos/eng/forge/actions/workflows/forge-planner-claude.yml/runs?event=workflow_dispatch&per_page=30"
    )
    assert "--paginate" not in args and hub.calls[0].token == "engine-token"


def test_b158_the_title_must_match_exactly_and_the_newest_matching_run_wins() -> None:
    runs = {
        "forge-ba-claude.yml": [
            run_json(1, title("ba"), "2026-11-18T09:00:01Z"),
            run_json(3, title("ba"), "2026-11-18T09:00:09Z"),
            run_json(2, title("ba"), "2026-11-18T09:00:05Z"),
            run_json(4, "forge-ba-claude o/r#123", "2026-11-18T09:01:00Z"),
            run_json(5, "forge-ba-claude o/x#12", "2026-11-18T09:01:00Z"),
            run_json(6, "forge-planner-claude o/r#12", "2026-11-18T09:01:00Z"),
        ]
    }
    assert orch(FakeGh(runs=runs)).find_run("ba", SINCE) == "3"


def test_b159_a_failed_lookup_is_not_found_and_retried(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(labels=["forge"], fail=[lambda a: a[0] == "api" and "/runs?" in a[1]])
    outcome = start(hub, capsys, AWAIT_FIND_TRIES="3")
    assert len([a for a in outcome.hub.argv() if a[0] == "api" and "/runs?" in a[1]]) == 3
    assert "did not start" in outcome.hub.posted[0]


# ---------------------------------------------------------------- sleep and the interval
@pytest.mark.parametrize(
    "seconds",
    [pytest.param(0.0, id="B160-zero"), pytest.param(-5.0, id="B160-negative"), pytest.param(math.nan, id="B160-nan")],
)
def test_b160_sleep_does_nothing_unless_positive(seconds: float) -> None:
    clock = FakeClock()
    orch(FakeGh(), clock).sleep(seconds)
    assert clock.sleeps == []


@pytest.mark.parametrize(
    ("seconds", "slept"),
    [
        pytest.param(20.0, 20.0, id="B160-twenty"),
        pytest.param(0.0005, 0.0, id="B160-below-a-millisecond"),
        pytest.param(1.2349, 1.234, id="B160-millisecond-resolution"),
        pytest.param(2147483.647, 2147483.647, id="B160-the-largest"),
    ],
)
def test_b160_sleep_has_millisecond_resolution(seconds: float, slept: float) -> None:
    clock = FakeClock()
    orch(FakeGh(), clock).sleep(seconds)
    assert clock.sleeps == [slept]


@pytest.mark.parametrize(
    "seconds",
    [
        pytest.param(math.inf, id="B160-infinity"),
        pytest.param(1e30, id="B160-huge"),
        pytest.param(922337203686.0, id="B160-past-timespan"),
    ],
)
def test_b160_a_wait_a_timespan_cannot_hold_is_an_overflow_exception(seconds: float) -> None:
    with pytest.raises(OverflowException, match="TimeSpan overflowed"):
        orch(FakeGh(), FakeClock()).sleep(seconds)


def test_b160_a_wait_above_int32_milliseconds_is_not_caught(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(ArgumentOutOfRangeException):
        orch(FakeGh(), FakeClock()).sleep(2147484.0)
    with pytest.raises(ArgumentOutOfRangeException):
        start(FakeGh(labels=["forge"]), capsys, AWAIT_INTERVAL="3000000")


def test_b160_an_infinite_interval_ends_the_run_with_an_overflow_error(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = start(FakeGh(labels=["forge"]), capsys, AWAIT_INTERVAL="Infinity")
    assert outcome.code == 1
    assert outcome.err.endswith(
        "[forge] error: OverflowException: TimeSpan overflowed because the duration is too long.\n"
    )


@pytest.mark.parametrize(
    ("text", "value"),
    [
        pytest.param("20", 20.0, id="B161-integer"),
        pytest.param("0", 0.0, id="B161-zero"),
        pytest.param("1.5", 1.5, id="B161-fraction"),
        pytest.param(".5", 0.5, id="B161-no-integer-part"),
        pytest.param("5.", 5.0, id="B161-no-fraction"),
        pytest.param("+.5", 0.5, id="B161-plus"),
        pytest.param("-2", -2.0, id="B161-minus"),
        pytest.param(" 5 ", 5.0, id="B161-white-around"),
        pytest.param("\t5\n", 5.0, id="B161-tab-newline"),
        pytest.param("1e3", 1000.0, id="B161-exponent"),
        pytest.param("1E+3", 1000.0, id="B161-exponent-plus"),
        pytest.param("1e-2", 0.01, id="B161-exponent-minus"),
        pytest.param("1.e5", 100000.0, id="B161-point-then-exponent"),
        pytest.param("1,000", 1000.0, id="B161-thousands"),
        pytest.param("1,,0", 10.0, id="B161-two-commas"),
        pytest.param("5,", 5.0, id="B161-trailing-comma"),
        pytest.param("1,000.5", 1000.5, id="B161-thousands-and-fraction"),
        pytest.param("1e999", math.inf, id="B161-beyond-the-range"),
        pytest.param("-1e999", -math.inf, id="B161-beyond-negative"),
        pytest.param("Infinity", math.inf, id="B161-infinity"),
        pytest.param("-Infinity", -math.inf, id="B161-minus-infinity"),
        pytest.param("+infinity", math.inf, id="B161-plus-infinity-lowercase"),
        pytest.param("INFINITY ", math.inf, id="B161-uppercase-trailing-white"),
    ],
)
def test_b161_the_interval_is_a_dot_net_double(text: str, value: float) -> None:
    assert parse_double(text) == value


@pytest.mark.parametrize("text", [pytest.param(t, id=f"B161-nan-{t}") for t in ("NaN", "nan", "-NaN", "+NaN")])
def test_b161_nan_in_any_case_is_nan(text: str) -> None:
    assert math.isnan(parse_double(text))


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(t, id=f"B161-bad-{i}")
        for i, t in enumerate(
            [
                "",
                ".",
                "-",
                "soon",
                "1_0",
                "0x10",
                "１２",
                "1.5.5",
                "1 2",
                "- 5",
                "(5)",
                "$5",
                "5-",
                "5+",
                "1e",
                "e5",
                "1e+",
                ",5",
                "1.,5",
                "Inf",
                "∞",
                "1d",
                " 5",
                "5 ",
                "\u00855",
                "+-5",
                "NaN1",
                "- Infinity",
                "1e5.5",
            ]
        )  # fmt: skip
    ],
)
def test_b161_anything_else_is_a_format_exception(text: str) -> None:
    with pytest.raises(FormatException) as error:
        parse_double(text)
    assert str(error.value) == f"The input string '{text}' was not in a correct format."


def test_b161_the_interval_is_parsed_after_the_dispatch(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = start(FakeGh(labels=["forge"]), capsys, AWAIT_INTERVAL="soon")
    assert outcome.hub.dispatched() == ["forge-ba-claude.yml"] and outcome.code == 1


# ---------------------------------------------------------------- the find loop and the poll loop
def test_b162_each_miss_sleeps_the_interval_including_the_last(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = start(FakeGh(labels=["forge"]), capsys, AWAIT_FIND_TRIES="3", AWAIT_INTERVAL="5")
    assert outcome.clock.sleeps == [5.0, 5.0, 5.0]


def test_b163_no_run_is_a_blocked_request_with_the_title_in_the_message(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = start(FakeGh(labels=["forge"]), capsys)
    assert (
        "The `ba` run did not start: no run titled `forge-ba-claude o/r#12` appeared after the dispatch."
        in outcome.hub.posted[0]
    )
    assert "blocked" in outcome.hub.label_set() and outcome.code == 0


def test_b164_the_run_found_is_logged(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = start(queued(), capsys, AWAIT_MAX="0")
    assert "[forge] waiting for ba run 101\n" in outcome.err


def test_b165_the_poll_splits_on_white_space_and_pads_and_a_failed_poll_keeps_polling(
    capsys: pytest.CaptureFixture[str],
) -> None:
    failures = [2]

    def fail_twice(args: tuple[str, ...]) -> bool:
        if args[0] == "api" and args[1].endswith("/runs/101") and failures[0] > 0:
            failures[0] -= 1
            return True
        return False

    hub = queued(fail=[fail_twice], comments=[cm(result("ba", "complete"), T)],
                 raw={"GET repos/eng/forge/actions/runs/101": "completed \tsuccess  2026-11-18T09:00:08Z\n"})  # fmt: skip  # noqa: E501
    outcome = start(hub, capsys)
    assert "forge-planner-claude.yml" in hub.dispatched()  # the completed run's result was read and acted on
    assert [e for e in outcome.err.split("\n") if e.startswith("[forge] ba run")] == [
        "[forge] ba run 101 completed: success"
    ]
    assert failures == [0]  # both failures were polled through, with no log line of their own


@pytest.mark.parametrize(
    "conclusion", [pytest.param(c, id=f"B166-{c}") for c in ("success", "failure", "cancelled", "timed_out")]
)
def test_b166_a_completed_run_ends_the_poll_whatever_the_conclusion(
    conclusion: str, capsys: pytest.CaptureFixture[str]
) -> None:
    hub = queued(
        run_info={"101": {"status": "completed", "conclusion": conclusion, "run_started_at": "2026-11-18T09:00:08Z"}}
    )
    outcome = start(hub, capsys)
    assert f"[forge] ba run 101 completed: {conclusion}\n" in outcome.err


def test_b167_the_maximum_is_checked_after_the_completed_check(capsys: pytest.CaptureFixture[str]) -> None:
    hub = queued(run_info={"101": {"status": "completed", "conclusion": "failure"}})
    outcome = start(hub, capsys, AWAIT_MAX="0")
    assert "ended with `failure`" in outcome.hub.posted[0]  # not "did not finish"


def test_b167_waited_plus_elapsed_reaching_the_maximum_blocks(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = start(queued(), capsys, AWAIT_MAX="100", AWAIT_INTERVAL="30", FORGE_TOKEN_BUDGET="3300")
    assert outcome.clock.sleeps == [30.0, 30.0, 30.0, 30.0 - 0]  # 0, 30, 60, 90 s polled; 120 >= 100 stops
    assert "did not finish within 100 seconds" in outcome.hub.posted[0]


def test_b168_the_token_budget_hands_the_wait_off(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = start(queued(), capsys, AWAIT_MAX="100000", AWAIT_INTERVAL="1000", FORGE_TOKEN_BUDGET="2500")
    assert outcome.hub.dispatched() == ["forge-ba-claude.yml", "forge-orchestrator.yml"]
    assert outcome.clock.sleeps == [1000.0, 1000.0, 1000.0]  # 0, 1000, 2000 s polled; 3000 >= 2500


def test_b169_the_interval_is_slept_after_the_budget_check_between_polls(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = start(queued(), capsys, AWAIT_MAX="100000", AWAIT_INTERVAL="10", FORGE_TOKEN_BUDGET="0")
    assert outcome.clock.sleeps == []  # the budget (0) ran out at the first poll, before any sleep
    again = start(queued(), capsys, AWAIT_MAX="25", AWAIT_INTERVAL="10")
    assert again.clock.sleeps == [10.0, 10.0, 10.0]


def test_b170_completion_sets_the_agent_the_conclusion_and_the_start_time(capsys: pytest.CaptureFixture[str]) -> None:
    hub = queued(run_info={"101": {"status": "completed", "conclusion": None, "run_started_at": None}})
    orchestrator = orch(hub, FakeClock(), **{**AWAIT, "FORGE_NOW": SINCE})
    assert orchestrator.await_run("ba", SINCE) == 0
    assert (orchestrator.agent, orchestrator.conclusion, orchestrator.run_started_at) == ("ba", "", SINCE)
    assert "completed: unknown\n" in capsys.readouterr().err
    done = queued(
        run_info={"101": {"status": "completed", "conclusion": "success", "run_started_at": "2026-11-18T09:00:08Z"}}
    )
    other = orch(done, FakeClock(), **AWAIT)
    other.await_run("ba", SINCE)
    assert (other.conclusion, other.run_started_at) == ("success", "2026-11-18T09:00:08Z")


def test_b171_a_run_without_a_conclusion_blocks_with_empty_backticks(capsys: pytest.CaptureFixture[str]) -> None:
    hub = queued(
        run_info={"101": {"status": "completed", "conclusion": None, "run_started_at": "2026-11-18T09:00:08Z"}}
    )
    outcome = start(hub, capsys)
    assert "The `ba` run ended with ``." in outcome.hub.posted[0]


def test_b172_drive_does_nothing_unless_the_wait_is_exactly_on(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = start(chain(), capsys, FORGE_AWAIT="yes")
    assert outcome.hub.dispatched() == ["forge-ba-claude.yml"]


def test_b173_each_dispatched_agent_is_waited_for_in_turn(capsys: pytest.CaptureFixture[str]) -> None:
    comments = [cm(result("ba", "complete"), "2026-11-18T09:05:00Z"), cm(plan("src/a.cs"), "2026-11-18T09:10:00Z")]
    outcome = start(chain(pulls=P7, comments=comments), capsys)
    assert outcome.hub.dispatched() == ["forge-ba-claude.yml", "forge-planner-claude.yml"]
    assert outcome.hub.label_set() == {"forge", "spec-review"} and outcome.hub.posted == []


@pytest.mark.parametrize(
    ("stages", "limit", "blocked"),
    [
        pytest.param("0", "1", False, id="B174-within"),
        pytest.param("1", "1", True, id="B174-over"),
        pytest.param("12", "12", True, id="B174-default"),
    ],
)
def test_b174_more_stages_than_the_limit_block(
    stages: str, limit: str, blocked: bool, capsys: pytest.CaptureFixture[str]
) -> None:
    outcome = start(chain(), capsys, P_STAGES=stages, FORGE_MAX_STAGES=limit)
    assert ("too many stages in one orchestration" in "".join(outcome.hub.posted)) is blocked
    if blocked:
        assert f"(limit {limit})." in outcome.hub.posted[0]


def test_b174_a_stage_count_past_the_long_range_wraps_around_and_passes_the_limit(
    capsys: pytest.CaptureFixture[str],
) -> None:
    outcome = start(chain(), capsys, P_STAGES="9223372036854775807", FORGE_MAX_STAGES="1")
    assert "too many stages" not in "".join(outcome.hub.posted)  # long.MaxValue + 1 is long.MinValue in C#


def test_b175_each_outcome_of_the_wait_has_its_own_ending(capsys: pytest.CaptureFixture[str]) -> None:
    ok = start(chain(), capsys)
    assert ok.hub.dispatched()[0] == "forge-ba-claude.yml" and "ended with" not in "".join(ok.hub.posted)
    assert "did not start" in start(FakeGh(labels=["forge"]), capsys).hub.posted[0]
    assert "did not finish" in start(queued(), capsys, AWAIT_MAX="0").hub.posted[0]
    assert start(queued(), capsys, FORGE_TOKEN_BUDGET="0").hub.dispatched()[-1] == "forge-orchestrator.yml"


def test_b176_the_carried_wait_is_reset_after_a_stage_completes(capsys: pytest.CaptureFixture[str]) -> None:
    hub = chain(
        pulls=P7, comments=[cm(result("ba", "complete"), "2026-11-18T09:05:00Z")],
        run_info={"101": {"status": "completed", "conclusion": "success", "run_started_at": "2026-11-18T09:00:08Z"}, "102": {"status": "queued"}},  # noqa: E501
    )  # fmt: skip
    outcome = go(
        hub, capsys,
        {"FORGE_KIND": "resume", "P_AGENT": "ba", "P_SINCE": SINCE, "P_WAITED": "500", "P_STAGES": "0"},
        **{**AWAIT, "FORGE_TOKEN_BUDGET": "0", "AWAIT_MAX": "100000"},
    )  # fmt: skip
    assert outcome.hub.dispatches[-1][-2:] == ("-f", "waited=0") and "waited=500" not in " ".join(
        outcome.hub.dispatches[-1]
    )


def test_b177_the_hand_off_logs_the_total_and_counts_the_carried_seconds(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = go(
        queued(), capsys,
        {"FORGE_KIND": "resume", "P_AGENT": "ba", "P_SINCE": SINCE, "P_WAITED": "500"},
        **{**AWAIT, "FORGE_TOKEN_BUDGET": "0", "AWAIT_MAX": "100000"},
    )  # fmt: skip
    assert "[forge] handing off the wait for ba after 500s\n" in outcome.err
    assert outcome.hub.dispatches[-1][-2:] == ("-f", "waited=500")


def test_b178_the_hand_off_passes_the_stages_before_the_stage_waited_for(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = go(
        queued(), capsys, {"FORGE_KIND": "resume", "P_AGENT": "ba", "P_SINCE": SINCE, "P_STAGES": "4"},
        **{**AWAIT, "FORGE_TOKEN_BUDGET": "0"},
    )  # fmt: skip
    assert outcome.hub.dispatches[-1] == (
        "workflow", "run", "forge-orchestrator.yml", "--repo", "eng/forge", "--ref", "main", "-f", "target=o/r", "-f", "issue=12",  # noqa: E501
        "-f", "agent=ba", "-f", f"since={SINCE}", "-f", "stages=4", "-f", "waited=0",
    )  # fmt: skip


def test_b179_a_failed_hand_off_blocks_the_request(capsys: pytest.CaptureFixture[str]) -> None:
    hub = queued(fail=[lambda a: a[0] == "workflow" and "forge-orchestrator.yml" in a])
    outcome = start(hub, capsys, FORGE_TOKEN_BUDGET="0")
    assert outcome.code == 0 and "blocked" in outcome.hub.label_set()
    assert (
        outcome.hub.posted[0].count("The `ba` run was still going when the orchestrator's token was about to expire")
        == 1
    )
    assert outcome.hub.posted[0].count("then start the request again.") == 1


def test_b180_after_a_hand_off_this_run_exits_0_and_asks_once(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = start(queued(), capsys, FORGE_TOKEN_BUDGET="0")
    assert outcome.code == 0
    assert outcome.hub.dispatched().count("forge-orchestrator.yml") == 1 and outcome.hub.posted == []


@pytest.mark.parametrize(
    ("agent_name", "since"),
    [
        pytest.param("infra", SINCE, id="B181-agent"),
        pytest.param("", SINCE, id="B181-no-agent"),
        pytest.param("BA", SINCE, id="B181-agent-case"),
        pytest.param("ba", "", id="B181-no-since"),
        pytest.param("ba", "2026-11-18 08:59:50", id="B181-since-shape"),
        pytest.param("ba", "2026-11-18T08:59:50Z\n", id="B181-since-newline"),
        pytest.param("ba", "2026-02-30T08:59:50Z", id="B181-since-no-such-day"),
    ],
)
def test_b181_a_resume_with_bad_inputs_logs_and_does_nothing(
    agent_name: str, since: str, capsys: pytest.CaptureFixture[str]
) -> None:
    hub = FakeGh()
    outcome = go(hub, capsys, {"FORGE_KIND": "resume", "P_AGENT": agent_name, "P_SINCE": since}, **AWAIT)
    assert (outcome.code, outcome.err) == (0, "[forge] bad resume inputs\n") and not hub.gh_called()


def test_b182_the_waited_time_is_at_least_the_time_since_the_dispatch(capsys: pytest.CaptureFixture[str]) -> None:
    clock = FakeClock()
    orchestrator = orch(
        FakeGh(),
        clock,
        FORGE_KIND="resume",
        P_AGENT="ba",
        P_SINCE=SINCE,
        P_WAITED="3",
        FORGE_NOW="2026-11-18T09:20:00Z",
    )
    orchestrator.main()
    assert orchestrator.waited == 1210  # 09:20:00 - 08:59:50
    other = orch(
        FakeGh(),
        clock,
        FORGE_KIND="resume",
        P_AGENT="ba",
        P_SINCE=SINCE,
        P_WAITED="5000",
        FORGE_NOW="2026-11-18T09:20:00Z",
    )
    other.main()
    assert other.waited == 5000
    from_clock = orch(FakeGh(), clock, FORGE_KIND="resume", P_AGENT="ba", P_SINCE="2026-11-18T08:00:00Z")
    from_clock.main()
    assert from_clock.waited == 3600 and (from_clock.pending_agent, from_clock.pending_since) == (
        "ba",
        "2026-11-18T08:00:00Z",
    )
    future = orch(FakeGh(), clock, FORGE_KIND="resume", P_AGENT="ba", P_SINCE="2026-11-18T10:00:00Z")
    future.main()
    assert future.waited == 0  # a negative span truncates toward zero and never lowers the carried value


def test_b183_a_resumed_wait_reads_the_result_and_the_chain_goes_on(capsys: pytest.CaptureFixture[str]) -> None:
    hub = chain(
        pulls=P7,
        comments=[cm(result("ba", "complete"), "2026-11-18T09:05:00Z"), cm(plan("src/a.cs"), "2026-11-18T09:10:00Z")],
    )
    outcome = go(hub, capsys, {"FORGE_KIND": "resume", "P_AGENT": "ba", "P_SINCE": SINCE}, **AWAIT)
    assert outcome.hub.dispatched() == ["forge-planner-claude.yml"] and outcome.hub.label_set() == {
        "forge",
        "spec-review",
    }


def test_b184_an_invalid_forge_now_on_resume_is_a_format_exception(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = go(FakeGh(), capsys, {"FORGE_KIND": "resume", "P_AGENT": "ba", "P_SINCE": SINCE}, FORGE_NOW="09:00")
    assert outcome.code == 1 and outcome.err == "[forge] error: FormatException: FORGE_NOW is not a time: 09:00\n"


# ---------------------------------------------------------------- Main and Run
@pytest.mark.parametrize(
    "kind",
    [
        pytest.param("human", id="B185-human"),
        pytest.param("agent", id="B185-agent"),
        pytest.param("resume", id="B185-resume"),
    ],
)
def test_b185_the_three_kinds_run_their_handler(kind: str, capsys: pytest.CaptureFixture[str]) -> None:
    calls: list[str] = []
    orchestrator = orch(FakeGh(), FORGE_KIND=kind)
    orchestrator.handle_human = lambda: calls.append("human")  # type: ignore[method-assign]
    orchestrator.handle_agent = lambda: calls.append("agent")  # type: ignore[method-assign]
    orchestrator.resume = lambda: calls.append("resume")  # type: ignore[method-assign]
    orchestrator.drive = lambda: calls.append("drive")  # type: ignore[method-assign]
    assert orchestrator.main() == 0 and calls == [kind, "drive"]


def test_b185_an_unknown_kind_logs_returns_1_and_never_drives(capsys: pytest.CaptureFixture[str]) -> None:
    orchestrator = orch(FakeGh(), FORGE_KIND="deploy")
    orchestrator.drive = lambda: (_ for _ in ()).throw(AssertionError("drive"))  # type: ignore[method-assign]
    assert orchestrator.main() == 1 and capsys.readouterr().err == "[forge] unknown kind deploy\n"


def test_b186_drive_follows_the_handler_and_the_exit_code_is_0_even_when_blocked(
    capsys: pytest.CaptureFixture[str],
) -> None:
    outcome = start(chain(), capsys)
    assert outcome.code == 0
    assert agent("ba", FakeGh(), capsys, CONCLUSION="failure").code == 0


class _Boom(Exception):
    pass


@pytest.mark.parametrize(
    ("raised", "name"),
    [
        pytest.param(IOException("disk"), "IOException", id="B187-io"),
        pytest.param(Win32Exception("no gh"), "Win32Exception", id="B187-win32"),
    ],
)
def test_b187_run_logs_the_caught_exception_types_and_returns_1(
    raised: Exception, name: str, capsys: pytest.CaptureFixture[str]
) -> None:
    def process(argv: Any, env: Any) -> Any:
        raise raised

    assert (
        run(
            {
                **BASE_ENV,
                "FORGE_KIND": "human",
                "P_EVENT": "issues",
                "P_ACTION": "labeled",
                "P_LABEL": "forge",
                "P_SENDER": "alice",
            },
            process=process,
        )
        == 1
    )
    assert capsys.readouterr().err == f"[forge] error: {name}: {raised}\n"


@pytest.mark.parametrize(
    ("scenario", "name"),
    [
        pytest.param("missing", "KeyNotFoundException", id="B187-key-not-found"),
        pytest.param("gh", "ForgeError", id="B187-forge-error"),
        pytest.param("json", "JsonReaderException", id="B187-json"),
        pytest.param("format", "FormatException", id="B187-format"),
        pytest.param("overflow", "OverflowException", id="B187-overflow"),
    ],
)
def test_b187_each_listed_failure_is_logged_with_its_dot_net_type_name(
    scenario: str, name: str, capsys: pytest.CaptureFixture[str]
) -> None:
    hub = FakeGh(labels=["forge"], comments=[cm(result("ba", "complete"), T)])
    env: dict[str, str] = {
        **BASE_ENV,
        "FORGE_KIND": "agent",
        "AGENT": "ba",
        "CONCLUSION": "success",
        "RUN_STARTED_AT": "2026-11-18T09:00:00Z",
    }
    if scenario == "missing":
        del env["ISSUE"]
    elif scenario == "gh":
        hub.fail.append(lambda a: a[1].startswith("repos/o/r/pulls"))
    elif scenario == "json":
        hub.raw["GET repos/o/r/issues/12/comments"] = "{"
    elif scenario == "format":
        env.update({"FORGE_AWAIT": "1", "AWAIT_INTERVAL": "x"})
    else:
        env.update({"FORGE_AWAIT": "1", "AWAIT_FIND_TRIES": "99999999999"})
    assert run(env, process=hub, sleep=lambda s: None) == 1
    assert capsys.readouterr().err.split("\n")[-2].startswith(f"[forge] error: {name}: ")


@pytest.mark.parametrize(
    "exception",
    [
        pytest.param(_Boom("x"), id="B188-custom"),
        pytest.param(ValueError("v"), id="B188-value-error"),
        pytest.param(InvalidOperationException("i"), id="B188-invalid-operation"),
        pytest.param(KeyError("k"), id="B188-key-error"),
    ],
)
def test_b188_any_other_exception_is_not_caught(exception: Exception) -> None:
    def process(argv: Any, env: Any) -> Any:
        raise exception

    env = {
        **BASE_ENV,
        "FORGE_KIND": "human",
        "P_EVENT": "issues",
        "P_ACTION": "labeled",
        "P_LABEL": "forge",
        "P_SENDER": "alice",
    }
    with pytest.raises(type(exception)):
        run(env, process=process)


def test_b189_exit_1_comes_only_from_an_unknown_kind_and_the_catch(capsys: pytest.CaptureFixture[str]) -> None:
    assert go(FakeGh(), capsys, FORGE_KIND="x").code == 1
    assert go(FakeGh(), capsys, {"FORGE_KIND": "agent", "AGENT": "ba", "CONCLUSION": "failure"}).code == 0
    assert go(FakeGh(labels=["forge"]), capsys, {"FORGE_KIND": "human", "P_EVENT": "x"}).code == 0
    assert BOT
