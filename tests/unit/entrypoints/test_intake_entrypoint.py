"""Command and test hook behavior ported from intake.cs:183-249."""

from __future__ import annotations

import io
import json
import subprocess

import pytest

from agentic_forge.entrypoints.intake import run, serve_test

DEFAULT = {
    "EVENT_NAME": "issues",
    "ACTION": "labeled",
    "REPO": "me/app",
    "SENDER": "alice",
    "SENDER_TYPE": "User",
    "ISSUE": "7",
    "IS_PR": "false",
    "LABEL": "forge",
    "LABELS_JSON": "",
    "BOT_LOGIN": "forgebot",
    "DELIVERY": "run-1-1",
    "ENGINE_REPO": "eng/forge",
    "DISPATCH_TOKEN": "token",
}


class Success:
    def __call__(self, args: list[str], **kwargs: object) -> subprocess.CompletedProcess[bytes]:
        return subprocess.CompletedProcess(args, 0, b"", b"")


def test_run_reads_labels_forces_bot_login_and_prints_dispatch(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("agentic_forge.infrastructure.intake.intake_sender.shutil.which", lambda *a, **kw: "/gh")
    env = DEFAULT | {"LABEL": "retry", "LABELS_JSON": '["forge","blocked"]'}
    out, err = io.StringIO(), io.StringIO()
    assert run(env, out, err, Success()) == 0
    assert out.getvalue().splitlines() == [
        (
            'dispatch {"event":"issues","action":"labeled","target":"me/app","issue":7,'
            '"sender":"alice","delivery":"run-1-1","label":"retry"}'
        ),
        "dispatched",
    ]
    assert err.getvalue() == ""


def test_run_ignore_and_send_error() -> None:
    out, err = io.StringIO(), io.StringIO()
    assert run(DEFAULT | {"LABEL": "retry", "LABELS_JSON": '["blocked"]'}, out, err) == 0
    assert out.getvalue() == "ignore label is not on a request\n"
    assert err.getvalue() == ""
    out, err = io.StringIO(), io.StringIO()
    assert run(DEFAULT | {"DISPATCH_TOKEN": ""}, out, err) == 1
    assert out.getvalue().startswith("dispatch ")
    assert err.getvalue() == "no dispatch token\n"


def test_labels_json_null_and_invalid_values() -> None:
    out, err = io.StringIO(), io.StringIO()
    assert run(DEFAULT | {"LABEL": "retry", "LABELS_JSON": "null"}, out, err) == 0
    assert out.getvalue() == "ignore label is not on a request\n"
    for labels in ("not json", " ", "[1]"):
        with pytest.raises((ValueError, json.JSONDecodeError)):
            run(DEFAULT | {"LABELS_JSON": labels}, io.StringIO(), io.StringIO())


def test_hook_decide_send_and_error_protocol(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("agentic_forge.infrastructure.intake.intake_sender.shutil.which", lambda *a, **kw: "/gh")
    requests = [
        {"fn": "decide", "env": DEFAULT},
        {
            "fn": "send",
            "env": DEFAULT,
            "payload": '{"target":"me/app","issue":7,"label":"forge","sender":"alice","delivery":"run-1-1"}',
        },
        {"fn": "send", "env": {"ENGINE_REPO": "eng/forge"}, "payload": PAYLOAD_INVALID},
    ]
    inp = io.StringIO("".join(json.dumps(request) + "\n" for request in requests))
    out = io.StringIO()
    assert serve_test(inp, out, Success()) == 0
    lines = out.getvalue().splitlines()
    assert lines[0].startswith('@@{"ok":"dispatch ')
    assert lines[1] == '@@{"ok":null}'
    assert lines[2] == '@@{"error":"no dispatch token"}'


PAYLOAD_INVALID = "{}"


def test_hook_unknown_function_is_uncaught() -> None:
    with pytest.raises(ValueError, match="unknown fn"):
        serve_test(io.StringIO('{"fn":"unknown","env":{}}\n'), io.StringIO())


@pytest.mark.parametrize(
    ("env", "expected"),
    [
        pytest.param({}, "ignore event not handled\n", id="N210"),
        pytest.param(
            DEFAULT | {"LABEL": "retry", "LABELS_JSON": '["blocked"]'}, "ignore label is not on a request\n", id="N209"
        ),
    ],
)
def test_process_equivalent_cases(env: dict[str, str], expected: str) -> None:
    out = io.StringIO()
    assert run(env, out, io.StringIO()) == 0
    assert out.getvalue() == expected
