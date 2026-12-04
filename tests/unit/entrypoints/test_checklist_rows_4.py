"""Individually identified intake decision and hook checklist cases."""

from __future__ import annotations

import io
import json
import subprocess
from typing import Any

import pytest

from agentic_forge.application.intake.decide_intake import execute
from agentic_forge.domain.intake import IntakeInput, IntakeOutcome, decide
from agentic_forge.domain.intake.intake_ignore_reasons import text as ignore_text
from agentic_forge.entrypoints.intake import _event, render, run, serve_test

DEFAULT = {
    "EVENT_NAME": "issues",
    "ACTION": "labeled",
    "REPO": "me/app",
    "SENDER": "alice",
    "SENDER_TYPE": "User",
    "ISSUE": "7",
    "IS_PR": "false",
    "LABEL": "forge",
    "ISSUE_LABELS": "",
    "BOT_LOGIN": "my-forge[bot]",
    "DELIVERY": "run-1-1",
}


def decision(**changes: str) -> str:
    return render(execute(_event(DEFAULT | changes)))


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        pytest.param({"EVENT_NAME": "issues", "ACTION": "opened"}, "ignore event not handled", id="N1"),
        pytest.param({}, "dispatch", id="N2"),
        pytest.param({"SENDER_TYPE": "Bot"}, "ignore sender is a bot", id="N3"),
        pytest.param({"SENDER_TYPE": "bot"}, "dispatch", id="N4"),
        pytest.param({"SENDER": "someone[bot]"}, "ignore sender is a bot", id="N5"),
        pytest.param({"SENDER": "forgebot", "BOT_LOGIN": "forgebot"}, "ignore sender is a bot", id="N6"),
        pytest.param({"SENDER": "FORGEBOT", "BOT_LOGIN": "forgebot"}, "ignore sender is a bot", id="N7"),
        pytest.param({"SENDER": ""}, "ignore malformed sender", id="N8"),
        pytest.param({"SENDER": "forgebot", "BOT_LOGIN": ""}, "dispatch", id="N9"),
        pytest.param({"SENDER": "someone[bot]"}, "ignore sender is a bot", id="N10"),
        pytest.param({"REPO": "me/app\n"}, "ignore malformed target", id="N11"),
        pytest.param({"REPO": "other/repo"}, '"target":"other/repo"', id="N12"),
        pytest.param({"REPO": ""}, "ignore malformed target", id="N13"),
        pytest.param({"SENDER": "a[b]"}, "ignore malformed sender", id="N14"),
        pytest.param({"ISSUE": "7\n"}, "ignore malformed issue number", id="N15"),
        pytest.param({"ISSUE": "99999999999999999999"}, "ignore malformed issue number", id="N16"),
        pytest.param({"ISSUE": "9223372036854775808"}, "ignore malformed issue number", id="N17"),
        pytest.param({"ISSUE": "9223372036854775807"}, '"issue":9223372036854775807', id="N18"),
        pytest.param({"ISSUE": "99999999999999999999", "LABEL": "bogus"}, "ignore label not handled", id="N19"),
        pytest.param({"IS_PR": "true"}, "ignore pull request", id="N20"),
        pytest.param({"IS_PR": "True"}, "dispatch", id="N21"),
        pytest.param({"IS_PR": "true", "LABEL": "bogus"}, "ignore pull request", id="N22"),
        pytest.param({"LABEL": "Forge"}, "ignore label not handled", id="N23"),
        pytest.param({"LABEL": "ready-for-dev"}, '"label":"ready-for-dev"', id="N24"),
        pytest.param({"LABEL": "retry", "ISSUE_LABELS": "forge"}, '"label":"retry"', id="N25"),
        pytest.param(
            {"LABEL": "retry", "ISSUE_LABELS": "forge:claude\nnot-forge"},
            "ignore label is not on a request",
            id="N26",
        ),
        pytest.param({"LABEL": "clarified", "ISSUE_LABELS": ""}, "ignore label is not on a request", id="N27"),
        pytest.param({"LABEL": "retry", "ISSUE_LABELS": "forge\r"}, "ignore label is not on a request", id="N28"),
        pytest.param({"LABEL": "retry", "ISSUE_LABELS": " forge"}, "ignore label is not on a request", id="N29"),
        pytest.param({"LABEL": "retry", "ISSUE_LABELS": "forge"}, '"label":"retry"', id="N30"),
        pytest.param(
            {"SENDER_TYPE": "Bot", "REPO": "bad repo", "ISSUE": "0", "LABEL": "bad"},
            "ignore sender is a bot",
            id="N31",
        ),
        pytest.param({"SENDER": "bad sender[bot]", "SENDER_TYPE": "Bot"}, "ignore sender is a bot", id="N32"),
        pytest.param({"REPO": "not a repo", "SENDER": "bad sender"}, "ignore malformed target", id="N33"),
        pytest.param({"SENDER": "bad sender", "ISSUE": "0"}, "ignore malformed sender", id="N34"),
        pytest.param({"ISSUE": "0", "LABEL": "bogus"}, "ignore malformed issue number", id="N35"),
        pytest.param({"EVENT_NAME": "", "ACTION": ""}, "ignore event not handled", id="N36"),
        pytest.param({"EVENT_NAME": "issues", "ACTION": "labeled", "REPO": ""}, "ignore malformed target", id="N37"),
        pytest.param({"ACTION": "opened"}, "ignore event not handled", id="N38"),
        pytest.param({"ACTION": "opened"}, "ignore event not handled", id="N39"),
        pytest.param({"SENDER": "$(touch x)"}, "ignore malformed sender", id="N40"),
        pytest.param({"ACTION": "opened"}, "ignore event not handled", id="N41"),
        pytest.param({"SENDER_TYPE": "Bot"}, "ignore sender is a bot", id="N42"),
        pytest.param({"REPO": ""}, "ignore malformed target", id="N43"),
        pytest.param({"SENDER": "a b"}, "ignore malformed sender", id="N44"),
        pytest.param({"ISSUE": "0"}, "ignore malformed issue number", id="N45"),
        pytest.param({"IS_PR": "true"}, "ignore pull request", id="N46"),
        pytest.param({"LABEL": "bogus"}, "ignore label not handled", id="N47"),
        pytest.param({"LABEL": "retry", "ISSUE_LABELS": "blocked"}, "ignore label is not on a request", id="N48"),
        pytest.param({"DELIVERY": "run-9-2"}, '"delivery":"run-9-2"', id="N49"),
        pytest.param(
            {"DELIVERY": "run-9-2"},
            '"event":"issues","action":"labeled","target":"me/app","issue":7,"sender":"alice",'
            '"delivery":"run-9-2","label":"forge"',
            id="N50",
        ),
        pytest.param({"ISSUE": "7"}, '"issue":7', id="N51"),
        pytest.param(
            {"REPO": "Me/App", "SENDER": "bob", "LABEL": "clarified", "ISSUE_LABELS": "forge"},
            '"target":"Me/App"',
            id="N52",
        ),
        pytest.param({"DELIVERY": 'a"b<cé'}, "dispatch ", id="N53"),
        pytest.param({"DELIVERY": ""}, '"delivery":""', id="N54"),
        pytest.param({}, '"event":"issues"', id="N55"),
    ],
)
def test_checklist_decision_rows(changes: dict[str, str], expected: str) -> None:
    result = decision(**changes)
    if expected == "dispatch":
        assert result.startswith("dispatch ")
    elif expected == "ignore ":
        assert result.startswith("ignore ")
    else:
        assert expected in result
        assert result.startswith("dispatch ") if expected.startswith(('"', "dispatch ")) else result == expected


@pytest.mark.parametrize(
    ("env", "expected"),
    [
        pytest.param(None, "ignore event not handled", id="N87"),
        pytest.param({"LABEL": "retry", "LABELS_JSON": ""}, "ignore label is not on a request", id="N88"),
        pytest.param({"LABEL": "retry", "LABELS_JSON": '["forge","blocked"]'}, '"label":"retry"', id="N89"),
        pytest.param({"LABEL": "retry", "LABELS_JSON": "null"}, "ignore label is not on a request", id="N90"),
    ],
)
def test_run_mapping_rows(env: dict[str, str] | None, expected: str, monkeypatch: pytest.MonkeyPatch) -> None:
    out, err = io.StringIO(), io.StringIO()
    monkeypatch.setattr("agentic_forge.infrastructure.intake.intake_sender.shutil.which", lambda *a, **kw: "/gh")
    code = run(
        ({} if env is None else DEFAULT | env) | {"ENGINE_REPO": "eng/forge", "DISPATCH_TOKEN": "token"},
        out,
        err,
        lambda args, **kw: subprocess.CompletedProcess(args, 0, b"", b""),
    )
    assert expected in out.getvalue()
    assert err.getvalue() == ""
    assert code == 0


@pytest.mark.parametrize(
    ("env", "expected"),
    [
        pytest.param({"ACTION": "opened"}, "ignore event not handled", id="N92"),
        pytest.param(
            {"LABEL": "retry", "LABELS_JSON": '["blocked"]'},
            "ignore label is not on a request",
            id="N93",
        ),
    ],
)
def test_run_prints_decision_before_send_rows(env: dict[str, str], expected: str) -> None:
    out = io.StringIO()
    assert run(DEFAULT | env, out, io.StringIO()) == 0
    assert out.getvalue().splitlines() == [expected]


@pytest.mark.parametrize(
    "labels",
    [
        pytest.param("not json", id="N91-invalid"),
        pytest.param(" ", id="N91-whitespace"),
        pytest.param("[1]", id="N91-nonstring"),
    ],
)
def test_labels_json_failures_are_uncaught(labels: str) -> None:
    with pytest.raises((ValueError, json.JSONDecodeError)):
        run(DEFAULT | {"LABELS_JSON": labels}, io.StringIO(), io.StringIO())


def test_n94_run_prints_dispatched_after_success(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("agentic_forge.infrastructure.intake.intake_sender.shutil.which", lambda *a, **kw: "/gh")

    def call(args: Any, **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        return subprocess.CompletedProcess(args, 0, b"", b"")

    out, err = io.StringIO(), io.StringIO()
    assert run(DEFAULT | {"ENGINE_REPO": "eng/forge", "DISPATCH_TOKEN": "token"}, out, err, call) == 0
    assert out.getvalue().splitlines()[0].startswith("dispatch ")
    assert out.getvalue().splitlines()[1] == "dispatched"
    assert err.getvalue() == ""


def test_n95_run_catches_only_intake_error(monkeypatch: pytest.MonkeyPatch) -> None:
    from agentic_forge.infrastructure.intake.intake_error import IntakeError

    monkeypatch.setattr(
        "agentic_forge.entrypoints.intake.send",
        lambda *a, **kw: (_ for _ in ()).throw(IntakeError("send failed")),
    )
    out, err = io.StringIO(), io.StringIO()
    assert run(DEFAULT, out, err) == 1
    assert out.getvalue().startswith("dispatch ")
    assert "dispatched" not in out.getvalue()
    assert err.getvalue() == "send failed\n"


def test_n96_non_intake_send_error_is_not_caught(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "agentic_forge.entrypoints.intake.send",
        lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("boom")),
    )
    with pytest.raises(RuntimeError, match="boom"):
        run(DEFAULT, io.StringIO(), io.StringIO())


def test_n97_run_passes_rendered_payload_to_send(monkeypatch: pytest.MonkeyPatch) -> None:
    from agentic_forge.entrypoints import intake

    captured: list[str] = []
    monkeypatch.setattr(intake, "send", lambda payload, *a, **kw: captured.append(payload))
    assert run(DEFAULT, io.StringIO(), io.StringIO()) == 0
    assert captured == [render(execute(_event(DEFAULT)))[len("dispatch ") :]]


def test_n98_python_test_hook_is_always_available(monkeypatch: pytest.MonkeyPatch) -> None:
    from agentic_forge.entrypoints import intake

    source, output = io.StringIO(""), io.StringIO()
    monkeypatch.setattr("sys.stdin", source)
    monkeypatch.setattr("sys.stdout", output)
    assert intake.main(["--test"]) == 0
    assert output.getvalue() == ""


def test_n99_run_remains_available_without_build_flag() -> None:
    out, err = io.StringIO(), io.StringIO()
    assert run({}, out, err) == 0
    assert out.getvalue() == "ignore event not handled\n"


def test_n100_test_hook_eof_returns_zero() -> None:
    assert serve_test(io.StringIO(), io.StringIO()) == 0


def test_n101_decide_hook_emits_one_answer() -> None:
    request = {"fn": "decide", "env": DEFAULT}
    out = io.StringIO()
    assert serve_test(io.StringIO(json.dumps(request) + "\n"), out) == 0
    lines = out.getvalue().splitlines()
    assert len(lines) == 1
    assert json.loads(lines[0][2:]) == {"ok": decision()}


def test_n102_send_hook_success_emits_null(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("agentic_forge.infrastructure.intake.intake_sender.shutil.which", lambda *a, **kw: "/gh")
    request = {
        "fn": "send",
        "env": DEFAULT | {"ENGINE_REPO": "eng/forge", "DISPATCH_TOKEN": "token"},
        "payload": '{"target":"me/app","issue":7,"label":"forge","sender":"alice","delivery":"run-1-1"}',
    }
    out = io.StringIO()

    def call(args: Any, **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        return subprocess.CompletedProcess(args, 0, b"", b"")

    assert serve_test(io.StringIO(json.dumps(request) + "\n"), out, call) == 0
    assert out.getvalue() == '@@{"ok":null}\n'


def test_n103_send_hook_serializes_intake_error() -> None:
    request = {"fn": "send", "env": {}, "payload": "{}"}
    out = io.StringIO()
    assert serve_test(io.StringIO(json.dumps(request) + "\n"), out) == 0
    assert json.loads(out.getvalue()[2:]) == {"error": "no dispatch token"}


def test_n104_send_warning_precedes_hook_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("agentic_forge.infrastructure.intake.intake_sender.shutil.which", lambda *a, **kw: "/gh")
    request = {
        "fn": "send",
        "env": DEFAULT | {"ENGINE_REPO": "eng/forge", "DISPATCH_TOKEN": "token"},
        "payload": '{"target":"me/app","issue":7,"label":"forge","sender":"alice","delivery":"run-1-1"}',
    }
    out = io.StringIO()
    recorder = iter(
        [
            subprocess.CompletedProcess([], 1, b"", b"HTTP 403: denied token\n"),
            subprocess.CompletedProcess([], 0, b"", b""),
        ]
    )

    def call(args: Any, **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        return next(recorder)

    serve_test(io.StringIO(json.dumps(request) + "\n"), out, call)
    lines = out.getvalue().splitlines()
    assert lines[0].startswith("::warning::")
    assert lines[1] == '@@{"ok":null}'


def test_n105_unknown_hook_function_is_uncaught() -> None:
    with pytest.raises(ValueError, match="unknown fn"):
        serve_test(io.StringIO('{"fn":"other","env":{}}\n'), io.StringIO())


@pytest.mark.parametrize(
    "line",
    [
        pytest.param("\n", id="N106-blank"),
        pytest.param("not json\n", id="N106-json"),
        pytest.param('{"env":{}}\n', id="N106-no-fn"),
        pytest.param('{"fn":"decide"}\n', id="N106-no-env"),
        pytest.param('{"fn":"send","env":{}}\n', id="N106-no-payload"),
        pytest.param('{"fn":"decide","env":{"x":null}}\n', id="N106-null-env"),
    ],
)
def test_hook_bad_request_is_uncaught(line: str) -> None:
    with pytest.raises((ValueError, TypeError, KeyError, json.JSONDecodeError)):
        serve_test(io.StringIO(line), io.StringIO())


def test_n107_test_hook_honors_bot_login(monkeypatch: pytest.MonkeyPatch) -> None:
    request = {"fn": "decide", "env": DEFAULT | {"SENDER": "forgebot", "BOT_LOGIN": "forgebot"}}
    out = io.StringIO()
    serve_test(io.StringIO(json.dumps(request) + "\n"), out)
    assert json.loads(out.getvalue()[2:]) == {"ok": "ignore sender is a bot"}


def test_n108_hook_answer_is_compact_single_line() -> None:
    request = {"fn": "decide", "env": DEFAULT}
    out = io.StringIO()
    serve_test(io.StringIO(json.dumps(request) + "\n"), out)
    line = out.getvalue()
    assert line.endswith("\n")
    assert len(line.splitlines()) == 1
    assert '": ' not in line
    assert ", " not in line


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        pytest.param({"DELIVERY": "run-9-2"}, '"delivery":"run-9-2"', id="N163"),
        pytest.param(
            {"LABEL": "clarified", "ISSUE_LABELS": "forge", "SENDER": "bob", "REPO": "Me/App"},
            '"target":"Me/App"',
            id="N164",
        ),
        pytest.param({"ISSUE": "7"}, '"issue":7', id="N165"),
        pytest.param({"ACTION": "opened"}, "ignore ", id="N166"),
        pytest.param({"SENDER_TYPE": "Bot"}, "ignore ", id="N167"),
        pytest.param({"ISSUE": "x"}, "ignore ", id="N168"),
        pytest.param({"SENDER": "a\nb"}, "ignore ", id="N169"),
        pytest.param({}, "dispatch ", id="N170"),
        pytest.param({"SENDER": ""}, "ignore malformed sender", id="N171"),
        pytest.param({"SENDER": "bad sender[bot]", "SENDER_TYPE": "Bot"}, "ignore sender is a bot", id="N172"),
        pytest.param({"IS_PR": "true", "LABEL": "bogus"}, "ignore pull request", id="N173"),
        pytest.param({"REPO": "not a repo", "SENDER": "bad sender"}, "ignore malformed target", id="N174"),
        pytest.param({"SENDER": "bad sender", "ISSUE": "0"}, "ignore malformed sender", id="N175"),
        pytest.param({"ISSUE": "0", "LABEL": "bogus"}, "ignore malformed issue number", id="N176"),
        pytest.param({"EVENT_NAME": "", "ACTION": ""}, "ignore event not handled", id="N177"),
        pytest.param({"EVENT_NAME": "issues", "ACTION": "labeled", "REPO": ""}, "ignore malformed target", id="N178"),
    ],
)
def test_checklist_contract_rows(changes: dict[str, str], expected: str) -> None:
    assert expected in decision(**changes)


def test_n179_all_null_intake_fields_are_ignored() -> None:
    # Layered IntakeRulesTests.cs:217-220; Python mirrors its early event guard.
    all_null = IntakeInput(None, None, None, None, None, None, None, None, None, None, None)  # type: ignore[arg-type]
    result = decide(all_null)
    assert result.outcome is IntakeOutcome.IGNORE
    assert ignore_text(result.reason) == "event not handled"


def test_n180_null_intake_input_is_ignored() -> None:
    # Layered IntakeRulesTests.cs:217-221; Python decide(None) has the same guard.
    result = decide(None)
    assert result.outcome is IntakeOutcome.IGNORE
    assert ignore_text(result.reason) == "event not handled"


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        pytest.param({}, '"label":"forge"', id="N212"),
        pytest.param({"LABEL": "ready-for-dev"}, '"label":"ready-for-dev"', id="N213"),
        pytest.param({"LABEL": "retry", "ISSUE_LABELS": "forge\nblocked"}, '"label":"retry"', id="N214"),
        pytest.param({"LABEL": "retry", "ISSUE_LABELS": "blocked"}, "ignore label is not on a request", id="N215"),
        pytest.param({"LABEL": "bug"}, "ignore label not handled", id="N216"),
        pytest.param({"LABEL": "forge:claude"}, "ignore label not handled", id="N217"),
        pytest.param({"LABEL": "not-forge"}, "ignore label not handled", id="N218"),
        pytest.param({"LABEL": "forge "}, "ignore label not handled", id="N219"),
        pytest.param({"LABEL": "Forge"}, "ignore label not handled", id="N220"),
        pytest.param({"LABEL": ""}, "ignore label not handled", id="N221"),
        pytest.param({"ACTION": "opened"}, "ignore event not handled", id="N222"),
        pytest.param({"ACTION": "unlabeled"}, "ignore event not handled", id="N223"),
        pytest.param(
            {"EVENT_NAME": "issue_comment", "ACTION": "edited", "ISSUE_LABELS": "forge"},
            "ignore event not handled",
            id="N224",
        ),
        pytest.param({"EVENT_NAME": "push"}, "ignore event not handled", id="N225"),
        pytest.param({"EVENT_NAME": ""}, "ignore event not handled", id="N226"),
        pytest.param(
            {"EVENT_NAME": "issue_comment", "ACTION": "created", "ISSUE_LABELS": "forge"},
            "ignore event not handled",
            id="N227",
        ),
        pytest.param(
            {"LABEL": "clarified", "ISSUE_LABELS": "bug\nforge\nneeds-clarification"},
            '"label":"clarified"',
            id="N228",
        ),
        pytest.param({"LABEL": "clarified", "ISSUE_LABELS": "bug"}, "ignore label is not on a request", id="N229"),
        pytest.param(
            {"LABEL": "clarified", "ISSUE_LABELS": "forge:claude"},
            "ignore label is not on a request",
            id="N230",
        ),
        pytest.param(
            {"LABEL": "clarified", "ISSUE_LABELS": "not-forge"},
            "ignore label is not on a request",
            id="N231",
        ),
        pytest.param(
            {"LABEL": "clarified", "ISSUE_LABELS": "forge", "IS_PR": "true"},
            "ignore pull request",
            id="N232",
        ),
        pytest.param({"IS_PR": "true"}, "ignore pull request", id="N233"),
        pytest.param({"SENDER_TYPE": "Bot"}, "ignore sender is a bot", id="N234"),
        pytest.param({"SENDER": "someone[bot]"}, "ignore sender is a bot", id="N235"),
        pytest.param({"SENDER": "MY-FORGE[bot]", "BOT_LOGIN": "my-forge[bot]"}, "ignore sender is a bot", id="N236"),
        pytest.param({"SENDER": "forgebot", "BOT_LOGIN": "forgebot"}, "ignore sender is a bot", id="N237"),
        pytest.param({"REPO": "other/repo"}, '"target":"other/repo"', id="N238"),
        pytest.param({"REPO": "ME/APP"}, '"target":"ME/APP"', id="N239"),
        pytest.param({"REPO": "app"}, "ignore malformed target", id="N240"),
        pytest.param({"REPO": "me/app/extra"}, "ignore malformed target", id="N241"),
        pytest.param({"REPO": "me/a pp"}, "ignore malformed target", id="N242"),
        pytest.param({"REPO": "/app"}, "ignore malformed target", id="N243"),
        pytest.param({"REPO": "me/"}, "ignore malformed target", id="N244"),
        pytest.param({"REPO": "me/app;x"}, "ignore malformed target", id="N245"),
        pytest.param({"REPO": "me/app\n"}, "ignore malformed target", id="N246"),
        pytest.param({"ISSUE": "abc"}, "ignore malformed issue number", id="N247"),
        pytest.param({"ISSUE": "0"}, "ignore malformed issue number", id="N248"),
        pytest.param({"ISSUE": "007"}, "ignore malformed issue number", id="N249"),
        pytest.param({"ISSUE": "-1"}, "ignore malformed issue number", id="N250"),
        pytest.param({"ISSUE": ""}, "ignore malformed issue number", id="N251"),
        pytest.param({"ISSUE": "1 2"}, "ignore malformed issue number", id="N252"),
        pytest.param({"ISSUE": "7.5"}, "ignore malformed issue number", id="N253"),
        pytest.param({"ISSUE": "7\n"}, "ignore malformed issue number", id="N254"),
        pytest.param({"SENDER": "a b"}, "ignore malformed sender", id="N255"),
        pytest.param({"SENDER": 'a"b'}, "ignore malformed sender", id="N256"),
        pytest.param({"SENDER": "x$(touch /tmp/x)"}, "ignore malformed sender", id="N257"),
        pytest.param({"SENDER": "x`touch /tmp/x`"}, "ignore malformed sender", id="N258"),
        pytest.param({"SENDER": "a\nb"}, "ignore malformed sender", id="N259"),
        pytest.param({"SENDER": "a;b"}, "ignore malformed sender", id="N260"),
        pytest.param({"SENDER": ""}, "ignore malformed sender", id="N261"),
        pytest.param({"SENDER": "alice\n"}, "ignore malformed sender", id="N262"),
        pytest.param({"DELIVERY": "run-9-2"}, '"delivery":"run-9-2"', id="N263"),
        pytest.param({"ISSUE": "7"}, '"issue":7', id="N264"),
        pytest.param(
            {"LABEL": "clarified", "ISSUE_LABELS": "forge", "SENDER": "bob", "REPO": "Me/App"},
            '"target":"Me/App"',
            id="N265",
        ),
        pytest.param({"ACTION": "opened"}, "ignore ", id="N266"),
        pytest.param({"SENDER_TYPE": "Bot"}, "ignore ", id="N267"),
        pytest.param({"ISSUE": "x"}, "ignore ", id="N268"),
        pytest.param({"SENDER": "a\nb"}, "ignore ", id="N269"),
        pytest.param({}, "dispatch ", id="N270"),
    ],
)
def test_checklist_regression_rows(changes: dict[str, str], expected: str) -> None:
    result = decision(**changes)
    assert expected in result
    if expected.startswith("ignore"):
        assert result == expected or expected == "ignore "
