"""The FORGE_TEST hook of orchestrate.cs:1123-1164, through serve() and main()."""

from __future__ import annotations

import io
import json

import pytest

from agentic_forge.entrypoints.orchestrate import main
from agentic_forge.entrypoints.orchestrate.test_hook import serve


def answer(*lines: str) -> str:
    output = io.StringIO()
    assert serve(io.StringIO("".join(line + "\n" for line in lines)), output) == 0
    return output.getvalue()


def request(fn: str, *args: object) -> str:
    return json.dumps({"fn": fn, "args": list(args)})


def test_one_answer_line_per_request_and_exit_zero_at_the_end_of_input() -> None:
    assert answer(request("fresh", "a", "a"), request("fresh", "a", "b")) == "@@true\n@@false\n"


def test_no_requests_no_answers() -> None:
    assert answer() == ""


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        pytest.param(request("paths_of", "```yaml\npaths: [x]\n```"), '@@["x"]\n', id="paths_of"),
        pytest.param(request("paths_of", "```yaml\npaths: v\n```"), "@@null\n", id="paths_of-unreadable"),
        pytest.param(request("paths_of", "none"), "@@[]\n", id="paths_of-absent"),
        pytest.param(request("result_status", "```yaml\nstatus: ready\n```"), '@@"ready"\n', id="result_status"),
        pytest.param(request("result_tasks", "```yaml\ntasks:\n  app: 2\n```", "app"), '@@"2"\n', id="result_tasks"),
        pytest.param(request("fresh", "a", "a"), "@@true\n", id="fresh"),
        pytest.param(request("as_count", "7"), "@@7\n", id="as_count"),
        pytest.param(request("as_count", "x"), "@@0\n", id="as_count-text"),
        pytest.param(request("as_count", "9223372036854775807"), "@@9223372036854775807\n", id="as_count-int64-max"),
        pytest.param(request("sensitive_hits", ["infra/a", "b"], "infra/"), '@@["infra/a"]\n', id="sensitive_hits"),
        pytest.param(request("scope_violations_of", ["x"], "12", []), '@@["x"]\n', id="scope_violations_of"),
        pytest.param(request("unapproved_sensitive", ["s/x"], [], "s/"), '@@["s/x"]\n', id="unapproved_sensitive"),
        pytest.param(request("token_budget", "30"), "@@30\n", id="token_budget"),
        pytest.param(request("token_budget", "99999"), "@@3300\n", id="token_budget-cap"),
    ],
)
def test_each_function(line: str, expected: str) -> None:
    assert answer(line) == expected


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        pytest.param(
            request("result_status", "```yaml\nstatus: '<x+&>'\n```"),
            '@@"\\u0027\\u003Cx\\u002B\\u0026\\u003E\\u0027"\n',
            id="html",
        ),
        pytest.param(request("result_status", "```yaml\nstatus: \u00e9\n```"), '@@"\\u00E9"\n', id="non-ascii"),
        pytest.param(request("result_status", "```yaml\nstatus: \U0001f600\n```"), '@@"\\uD83D\\uDE00"\n', id="astral"),
    ],
)
def test_answers_use_the_dotnet_encoder(line: str, expected: str) -> None:
    assert answer(line) == expected


def test_a_value_beyond_int64_aborts_without_an_answer() -> None:
    output = io.StringIO()
    with pytest.raises(OverflowError):
        serve(io.StringIO(request("as_count", "9" * 20) + "\n"), output)
    assert output.getvalue() == ""


def test_the_requests_before_a_failure_are_answered() -> None:
    output = io.StringIO()
    with pytest.raises(ValueError, match="unknown fn nope"):
        serve(io.StringIO(request("fresh", "a", "a") + "\n" + request("nope") + "\n"), output)
    assert output.getvalue() == "@@true\n"


@pytest.mark.parametrize(
    "line",
    [
        pytest.param("not json", id="malformed"),
        pytest.param("", id="blank-line"),
        pytest.param('{"fn": "fresh"}', id="no-args"),
        pytest.param('{"args": []}', id="no-fn"),
        pytest.param('{"fn": 1, "args": []}', id="fn-not-a-string"),
        pytest.param(request("fresh", 1, 2), id="argument-not-a-string"),
    ],
)
def test_a_malformed_request_aborts_without_an_answer(line: str) -> None:
    output = io.StringIO()
    with pytest.raises((ValueError, TypeError, KeyError)):
        serve(io.StringIO(line + "\n"), output)
    assert output.getvalue() == ""


def test_serve_defaults_to_the_standard_streams(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("sys.stdin", io.StringIO(request("token_budget", "5") + "\n"))
    assert serve() == 0
    assert capsys.readouterr().out == "@@5\n"


def test_main_test_serves_the_hook(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr("sys.stdin", io.StringIO(request("fresh", "b", "a") + "\n"))
    assert main(["--test"]) == 0
    assert capsys.readouterr().out == "@@true\n"


@pytest.mark.parametrize("args", [["--test", "x"], ["run"], ["intake"]])
def test_main_without_test_is_a_usage_error(args: list[str], capsys: pytest.CaptureFixture[str]) -> None:
    assert main(args) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "usage" in captured.err


def test_main_without_arguments_runs_the_orchestration(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("os.environ", {})
    assert main([]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == "[forge] error: KeyNotFoundException: missing environment variable TARGET\n"
