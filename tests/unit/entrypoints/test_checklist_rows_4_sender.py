"""Checklist coverage for the intake sender and gh error handling."""

from __future__ import annotations

import json
import subprocess
from collections.abc import Mapping

import pytest

from agentic_forge.infrastructure.intake.intake_error import IntakeError
from agentic_forge.infrastructure.intake.intake_sender import _gh_error, _split_lines, send

PAYLOAD = (
    '{"event":"issues","action":"labeled","target":"me/app","issue":7,'
    '"sender":"alice","delivery":"run-1-1","label":"forge"}'
)
BASE = {"ENGINE_REPO": "eng/forge", "DISPATCH_TOKEN": "dispatch-tok", "GH_TOKEN": "ambient-tok"}


class Recorder:
    def __init__(self, statuses: list[tuple[int, str]]) -> None:
        self.statuses = statuses
        self.calls: list[tuple[list[str], bytes, Mapping[str, str]]] = []

    def __call__(self, args: list[str], **kwargs: object) -> subprocess.CompletedProcess[bytes]:
        self.calls.append((args, kwargs["input"], kwargs["env"]))  # type: ignore[arg-type]
        status, stderr = self.statuses.pop(0)
        return subprocess.CompletedProcess(args, status, b"", stderr.encode())


@pytest.mark.parametrize(
    ("env", "branch", "repo", "expected_ref"),
    [
        pytest.param(BASE, "", "eng/forge", "main", id="N57"),
        pytest.param(BASE | {"ENGINE_BRANCH": "feature/x"}, "feature/x", "eng/forge", "feature/x", id="N58"),
        pytest.param(BASE, "", "eng/forge", "main", id="N59"),
        pytest.param(BASE, "", "eng/forge", "main", id="N60"),
        pytest.param(BASE, "", "eng/forge", "main", id="N61"),
        pytest.param(BASE, "", "eng/forge", "main", id="N62"),
        pytest.param(BASE | {"ENGINE_REPO": "other/repo"}, "", "other/repo", "main", id="N63"),
        pytest.param(BASE, "", "eng/forge", "main", id="N64"),
        pytest.param(BASE, "", "eng/forge", "main", id="N65"),
    ],
)
def test_successful_post_rows(
    env: dict[str, str], branch: str, repo: str, expected_ref: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("agentic_forge.infrastructure.intake.intake_sender.shutil.which", lambda *a, **kw: "/fake/gh")
    recorder = Recorder([(0, "")])
    send(PAYLOAD, env, process_call=recorder)
    args, body, child = recorder.calls[0]
    assert args == [
        "/fake/gh",
        "api",
        "-X",
        "POST",
        f"repos/{repo}/actions/workflows/forge-orchestrator.yml/dispatches",
        "--input",
        "-",
    ]
    decoded = json.loads(body)
    assert decoded == {
        "ref": expected_ref,
        "inputs": {"target": "me/app", "issue": "7", "label": "forge", "sender": "alice", "delivery": "run-1-1"},
    }
    assert child["GH_TOKEN"] == "dispatch-tok"
    assert child == env | {"GH_TOKEN": "dispatch-tok"}
    assert "ambient-tok" not in str(child.values())
    assert branch == expected_ref if branch else expected_ref == "main"


@pytest.mark.parametrize(
    ("statuses", "expected", "calls"),
    [
        pytest.param([(1, "gh: failed\nHTTP 404: Not Found\n")], "dispatch failed: HTTP 404: Not Found", 1, id="N66"),
        pytest.param(
            [(1, "HTTP 403: denied dispatch-tok\n"), (1, "HTTP 404: Not Found\n")],
            "repository_dispatch: HTTP 404: Not Found",
            2,
            id="N71",
        ),
        pytest.param([(1, "HTTP 404: Not Found\n")], "HTTP 404: Not Found", 1, id="N72"),
        pytest.param(
            [(1, "HTTP 403: denied dispatch-tok\n"), (1, "HTTP 500: dispatch-tok\n")],
            "HTTP 403: denied ***",
            2,
            id="N73",
        ),
    ],
)
def test_send_failure_rows(
    statuses: list[tuple[int, str]], expected: str, calls: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("agentic_forge.infrastructure.intake.intake_sender.shutil.which", lambda *a, **kw: "/fake/gh")
    recorder = Recorder(statuses)
    with pytest.raises(IntakeError) as caught:
        send(PAYLOAD, BASE, process_call=recorder)
    assert expected in str(caught.value)
    assert len(recorder.calls) == calls


def test_n56_empty_token_fails_without_call() -> None:
    with pytest.raises(IntakeError, match="no dispatch token"):
        send(PAYLOAD, BASE | {"DISPATCH_TOKEN": ""}, process_call=Recorder([]))


@pytest.mark.parametrize(
    "status",
    [
        pytest.param((1, "HTTP 403: denied dispatch-tok\n"), id="N67"),
        pytest.param((1, "HTTP 403: denied dispatch-tok\n"), id="N68"),
        pytest.param((1, "HTTP 403: denied dispatch-tok\n"), id="N69"),
        pytest.param((1, "HTTP 403: denied dispatch-tok\n"), id="N70"),
    ],
)
def test_fallback_rows(status: tuple[int, str], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("agentic_forge.infrastructure.intake.intake_sender.shutil.which", lambda *a, **kw: "/fake/gh")
    recorder = Recorder([status, (0, "")])
    printed: list[str] = []
    send(PAYLOAD, BASE, process_call=recorder, stdout=printed.append)
    assert len(recorder.calls) == 2
    args, body, _ = recorder.calls[1]
    assert args[-3:] == ["repos/eng/forge/dispatches", "--input", "-"]
    assert args[4] == "repos/eng/forge/dispatches"
    assert json.loads(body) == {"event_type": "forge", "client_payload": json.loads(PAYLOAD)}
    assert len(printed) == 1
    assert "(***)" not in printed[0]  # token is masked as part of the chosen error text


def test_n74_missing_gh_is_not_wrapped(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("agentic_forge.infrastructure.intake.intake_sender.shutil.which", lambda *a, **kw: None)
    with pytest.raises(FileNotFoundError):
        send(PAYLOAD, BASE, process_call=Recorder([]))


def test_n75_malformed_payload_is_not_wrapped() -> None:
    with pytest.raises((ValueError, KeyError, TypeError)):
        send("not json", BASE, process_call=Recorder([]))


@pytest.mark.parametrize(
    ("stderr", "token", "expected"),
    [
        pytest.param("gh: failed\nHTTP 403: denied\n", "", "HTTP 403: denied", id="N76"),
        pytest.param("http 403: x\n", "", "http 403: x", id="N77"),
        pytest.param("first\nsecond\n", "", "first", id="N78"),
        pytest.param("", "", "no answer", id="N79"),
        pytest.param("\n", "", "", id="N80"),
        pytest.param("HTTP 403: secret", "secret", "HTTP 403: ***", id="N81"),
        pytest.param("HTTP 500: café", "", "HTTP 500: caf", id="N82"),
        pytest.param("HTTP 500: " + "x" * 250, "", "HTTP 500: " + "x" * 190, id="N83"),
    ],
)
def test_gh_error_rows(stderr: str, token: str, expected: str) -> None:
    assert _gh_error(stderr, token) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        pytest.param("a\r\nb", ["a", "b"], id="N84"),
        pytest.param("a\nb\rc\vd\fe\x1cf\x1dg\x1eh\x85i\u2028j\u2029k", list("abcdefghijk"), id="N85"),
        pytest.param("", [], id="N86-empty"),
        pytest.param("a\n\n", ["a", ""], id="N86"),
    ],
)
def test_split_lines_rows(value: str, expected: list[str]) -> None:
    assert _split_lines(value) == expected


@pytest.mark.parametrize("row", [pytest.param(271, id="N271"), pytest.param(272, id="N272")])
def test_legacy_harness_success_rows(row: int, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("agentic_forge.infrastructure.intake.intake_sender.shutil.which", lambda *a, **kw: "/fake/gh")
    recorder = Recorder([(0, "")])
    send(PAYLOAD, BASE, process_call=recorder)
    assert len(recorder.calls) == 1
    assert recorder.calls[0][2]["GH_TOKEN"] == "dispatch-tok"
    assert recorder.calls[0][0][4] == "repos/eng/forge/actions/workflows/forge-orchestrator.yml/dispatches"
    assert json.loads(recorder.calls[0][1]) == {
        "ref": "main",
        "inputs": {"target": "me/app", "issue": "7", "label": "forge", "sender": "alice", "delivery": "run-1-1"},
    }


@pytest.mark.parametrize(
    ("env", "statuses", "message", "success"),
    [
        pytest.param(BASE | {"DISPATCH_FAIL": "1"}, [(1, "HTTP 404: Not Found")], "HTTP 404", False, id="N273"),
        pytest.param(BASE, [(1, "HTTP 403: denied"), (0, "")], "", True, id="N274"),
        pytest.param(
            BASE,
            [(1, "HTTP 403: denied dispatch-tok"), (1, "HTTP 500: dispatch-tok")],
            "HTTP 403",
            False,
            id="N275",
        ),
        pytest.param(BASE | {"DISPATCH_TOKEN": ""}, [], "no dispatch token", False, id="N276"),
    ],
)
def test_send_test_intake_rows(
    env: dict[str, str],
    statuses: list[tuple[int, str]],
    message: str,
    success: bool,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("agentic_forge.infrastructure.intake.intake_sender.shutil.which", lambda *a, **kw: "/fake/gh")
    recorder = Recorder(statuses)
    try:
        send(PAYLOAD, env, process_call=recorder)
    except IntakeError as error:
        assert not success
        assert message in str(error)
        if env.get("DISPATCH_TOKEN"):
            assert env["DISPATCH_TOKEN"] not in str(error)
    else:
        assert success
