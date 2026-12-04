"""The 26 layered IntakeDecideCommandTests, adapted to intake.cs Run semantics."""

from __future__ import annotations

import io
import subprocess

import pytest

from agentic_forge.entrypoints.intake import run

BASE = {
    "EVENT_NAME": "issues",
    "ACTION": "labeled",
    "REPO": "me/app",
    "SENDER": "alice",
    "SENDER_TYPE": "User",
    "ISSUE": "7",
    "IS_PR": "false",
    "LABEL": "forge",
    "LABELS_JSON": "",
    "BOT_LOGIN": "my-forge[bot]",
    "DELIVERY": "run-1-1",
    "ENGINE_REPO": "eng/forge",
    "DISPATCH_TOKEN": "token",
}


class SuccessfulPost:
    def __call__(self, args: list[str], **kwargs: object) -> subprocess.CompletedProcess[bytes]:
        return subprocess.CompletedProcess(args, 0, b"", b"")


@pytest.mark.parametrize(
    ("overrides", "expected"),
    [
        pytest.param({"DELIVERY": "run-9-2"}, '"delivery":"run-9-2"', id="N182"),
        pytest.param(
            {"LABEL": "clarified", "LABELS_JSON": '["forge"]', "SENDER": "bob", "REPO": "Me/App"},
            '"label":"clarified"',
            id="N183",
        ),
        pytest.param({"LABEL": "retry", "LABELS_JSON": '["forge","blocked"]'}, '"label":"retry"', id="N184"),
        pytest.param(
            {"LABEL": "retry", "LABELS_JSON": '["forge:claude","not-forge"]'},
            "ignore label is not on a request",
            id="N185",
        ),
        pytest.param({"IS_PR": "true"}, "ignore pull request", id="N186"),
        pytest.param({"IS_PR": "True"}, '"label":"forge"', id="N187"),
        pytest.param({"IS_PR": ""}, '"label":"forge"', id="N188"),
        pytest.param({"EVENT_NAME": "issue_comment"}, "ignore event not handled", id="N189"),
        pytest.param({"ACTION": "opened"}, "ignore event not handled", id="N190"),
        pytest.param({"SENDER_TYPE": "Bot"}, "ignore sender is a bot", id="N191"),
        pytest.param({"SENDER": "someone[bot]"}, "ignore sender is a bot", id="N192"),
        pytest.param({"SENDER": "MY-FORGE[bot]"}, "ignore sender is a bot", id="N193"),
        pytest.param({"REPO": "me/app/extra"}, "ignore malformed target", id="N194"),
        pytest.param({"REPO": "me/app\n"}, "ignore malformed target", id="N195"),
        pytest.param({"SENDER": "a b"}, "ignore malformed sender", id="N196"),
        pytest.param({"SENDER": "alice\n"}, "ignore malformed sender", id="N197"),
        pytest.param({"ISSUE": "007"}, "ignore malformed issue number", id="N198"),
        pytest.param({"ISSUE": "99999999999999999999"}, "ignore malformed issue number", id="N199"),
        pytest.param({"LABEL": "Forge"}, "ignore label not handled", id="N200"),
        pytest.param({"LABEL": ""}, "ignore label not handled", id="N201"),
        pytest.param({"SENDER": "x$(touch /tmp/x)"}, "ignore malformed sender", id="N202"),
        pytest.param({"EVENT_NAME": "", "ACTION": ""}, "ignore event not handled", id="N203"),
        pytest.param({"EVENT_NAME": "issues", "ACTION": "labeled", "REPO": ""}, "ignore malformed target", id="N204"),
        pytest.param({"IS_PR": "true", "LABEL": "bogus"}, "ignore pull request", id="N205"),
        pytest.param({"REPO": "not a repo", "SENDER": "bad sender"}, "ignore malformed target", id="N206"),
        # Dotnet's verified JavaScriptEncoder escapes quote, <, and é; the brief's quoted
        # sample is markdown-escaped. Sources: intake.cs:89,91 and IntakeDecideCommandTests.cs:96-101.
        pytest.param({"DELIVERY": 'a"b<cé'}, r'"delivery":"a\u0022b\u003Cc\u00E9"', id="N207"),
    ],
)
def test_command_case_against_intake_run(
    overrides: dict[str, str], expected: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Every case translates IntakeDecideCommandTests.cs through intake.cs:183-204.
    # Run uses LABELS_JSON, clears BOT_LOGIN, and sends on a dispatch decision.
    monkeypatch.setattr("agentic_forge.infrastructure.intake.intake_sender.shutil.which", lambda *a, **kw: "/gh")
    out, err = io.StringIO(), io.StringIO()
    code = run(BASE | overrides, out, err, SuccessfulPost())
    assert code == 0
    assert err.getvalue() == ""
    line = out.getvalue().splitlines()[0]
    assert expected in line
    if line.startswith("dispatch "):
        assert out.getvalue().splitlines()[-1] == "dispatched"
    else:
        assert out.getvalue().splitlines() == [line]


def test_n208_process_dispatch_case_runs_send_too(monkeypatch: pytest.MonkeyPatch) -> None:
    # Layered CliApp/IntakeDecideCommand only decides; intake.cs:183-204 also sends.
    # Keep the CLI expectation from IntakeDecideProcessTests.cs:13-22 and assert Run's send.
    monkeypatch.setattr("agentic_forge.infrastructure.intake.intake_sender.shutil.which", lambda *a, **kw: "/gh")
    out, err = io.StringIO(), io.StringIO()
    assert run(BASE, out, err, SuccessfulPost()) == 0
    assert out.getvalue().splitlines() == [
        (
            'dispatch {"event":"issues","action":"labeled","target":"me/app","issue":7,'
            '"sender":"alice","delivery":"run-1-1","label":"forge"}'
        ),
        "dispatched",
    ]
    assert err.getvalue() == ""


def test_n211_extra_cli_arguments_are_usage_error(monkeypatch: pytest.MonkeyPatch) -> None:
    # CliApp's `intake decide extra` is layered-only; intake.cs exposes `intake` and `--test`.
    # Sources: intake.cs:30-35 and IntakeDecideProcessTests.cs:46-52.
    from agentic_forge.entrypoints.intake import main

    out, err = io.StringIO(), io.StringIO()
    monkeypatch.setattr("sys.stderr", err)
    assert main(["decide", "extra"]) == 2
    assert out.getvalue() == ""
    assert "usage:" in err.getvalue().lower()
