"""Transport and JSON behavior from intake.cs:96-171."""

from __future__ import annotations

import json
import subprocess
from collections.abc import Mapping

import pytest

from agentic_forge.infrastructure.intake.intake_error import IntakeError
from agentic_forge.infrastructure.intake.intake_sender import send

PAYLOAD = (
    '{"event":"issues","action":"labeled","target":"me/app","issue":7,'
    '"sender":"alice","delivery":"run-1-1","label":"forge"}'
)
ENV = {"ENGINE_REPO": "eng/forge", "DISPATCH_TOKEN": "dispatch-tok", "GH_TOKEN": "ambient-tok"}


class Recorder:
    def __init__(self, codes: list[tuple[int, str]]) -> None:
        self.calls: list[tuple[list[str], bytes, Mapping[str, str]]] = []
        self.codes = codes

    def __call__(self, args: list[str], **kwargs: object) -> subprocess.CompletedProcess[bytes]:
        self.calls.append((args, kwargs["input"], kwargs["env"]))  # type: ignore[arg-type]
        code, error = self.codes.pop(0)
        return subprocess.CompletedProcess(args, code, b"", error.encode())


def test_send_uses_resolved_gh_and_replaces_ambient_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PATH", "/fake-bin")
    monkeypatch.setattr(
        "agentic_forge.infrastructure.intake.intake_sender.shutil.which", lambda *a, **kw: "/fake-bin/gh"
    )
    recorder = Recorder([(0, "")])
    send(PAYLOAD, ENV, process_call=recorder)
    args, body, child = recorder.calls[0]
    assert args == [
        "/fake-bin/gh",
        "api",
        "-X",
        "POST",
        "repos/eng/forge/actions/workflows/forge-orchestrator.yml/dispatches",
        "--input",
        "-",
    ]
    assert json.loads(body) == {
        "ref": "main",
        "inputs": {"target": "me/app", "issue": "7", "label": "forge", "sender": "alice", "delivery": "run-1-1"},
    }
    assert child["GH_TOKEN"] == "dispatch-tok"
    assert "PATH" not in child
    assert "ambient-tok" not in str(child.values())


def test_send_falls_back_only_on_403_and_masks_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("agentic_forge.infrastructure.intake.intake_sender.shutil.which", lambda *a, **kw: "/fake/gh")
    recorder = Recorder([(1, "HTTP 403: Resource not accessible by personal access token dispatch-tok\n"), (0, "")])
    printed: list[str] = []
    send(PAYLOAD, ENV, process_call=recorder, stdout=printed.append)
    assert len(recorder.calls) == 2
    assert recorder.calls[1][0][-3:] == ["repos/eng/forge/dispatches", "--input", "-"]
    assert json.loads(recorder.calls[1][1]) == {"event_type": "forge", "client_payload": json.loads(PAYLOAD)}
    assert printed == [
        "::warning::workflow_dispatch refused (HTTP 403: Resource not accessible by personal access token ***). "
        "The dispatch token needs Actions: write on eng/forge (ADR-0031); sending repository_dispatch, which needs "
        "Contents: write, instead."
    ]


def test_send_errors_and_empty_token(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(IntakeError, match="no dispatch token"):
        send(PAYLOAD, {"ENGINE_REPO": "eng/forge"})
    monkeypatch.setattr("agentic_forge.infrastructure.intake.intake_sender.shutil.which", lambda *a, **kw: "/fake/gh")
    recorder = Recorder([(1, "gh: failed\nHTTP 404: Not Found\n")])
    with pytest.raises(IntakeError, match="HTTP 404: Not Found"):
        send(PAYLOAD, ENV, process_call=recorder)
    assert len(recorder.calls) == 1


def test_split_lines_and_error_filtering() -> None:
    from agentic_forge.infrastructure.intake.intake_sender import _gh_error, _split_lines

    assert _split_lines("a\r\nb\n\n") == ["a", "b", ""]
    assert _split_lines("a\v b\f c\x1cd\x1de\x1ef\x85g\u2028h\u2029i") == [
        "a",
        " b",
        " c",
        "d",
        "e",
        "f",
        "g",
        "h",
        "i",
    ]
    assert _gh_error("HTTP 500: café", "") == "HTTP 500: caf"
    assert _gh_error("", "") == "no answer"
    assert _gh_error("\n", "") == ""
    assert _gh_error("http 403: x\nHTTP 500: y", "") == "HTTP 500: y"
    assert len(_gh_error("HTTP 403: " + "x" * 250, "")) == 200
