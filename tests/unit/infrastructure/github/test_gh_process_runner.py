"""Process runner adapter checks without starting a process."""

from types import SimpleNamespace
from typing import Any

import pytest

from agentic_forge.infrastructure.github import gh_process_runner
from agentic_forge.infrastructure.github.gh_process_runner import GhProcessRunner


def test_process_configuration_and_output_are_forwarded(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[list[str], dict[str, Any]]] = []

    def fake_run(arguments: list[str], **options: Any) -> SimpleNamespace:
        calls.append((arguments, options))
        return SimpleNamespace(returncode=7, stdout=" out \n", stderr=" err \n")

    monkeypatch.setattr(gh_process_runner.subprocess, "run", fake_run)
    monkeypatch.setenv("GH_TOKEN", "inherited")
    result = GhProcessRunner("provided-token").run(["field with spaces", "$(not shell)"])
    assert result.exit_code == 7 and result.stdout == " out \n" and result.stderr == " err \n"
    argv, options = calls[0]
    assert argv == ["gh", "field with spaces", "$(not shell)"]
    assert options["env"]["GH_PROMPT_DISABLED"] == "1" and options["env"]["GH_TOKEN"] == "provided-token"
    assert options["stdin"] is None and options["capture_output"] is True
    assert options["text"] is True and options["encoding"] == "utf-8" and options["errors"] == "replace"
    assert "timeout" not in options and "shell" not in options


def test_process_runner_null_token_and_start_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict[str, Any]] = []

    def fake_run(arguments: list[str], **options: Any) -> SimpleNamespace:
        calls.append(options)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setenv("GH_TOKEN", "inherited")
    monkeypatch.setattr(gh_process_runner.subprocess, "run", fake_run)
    GhProcessRunner("").run([])
    assert calls[0]["env"]["GH_TOKEN"] == "inherited"
    monkeypatch.setattr(gh_process_runner.subprocess, "run", lambda *_args, **_kwargs: None)
    with pytest.raises(RuntimeError, match="could not start gh"):
        GhProcessRunner().run([])
    with pytest.raises(TypeError):
        GhProcessRunner().run(None)  # type: ignore[arg-type]
