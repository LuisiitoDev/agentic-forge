"""Intake rules translated from IntakeRulesTests.cs and IntakeCase.cs."""

from __future__ import annotations

import pytest

from agentic_forge.application.intake.decide_intake import execute
from agentic_forge.application.intake.intake_event import IntakeEvent
from agentic_forge.domain.intake import IntakeIgnoreReason, IntakeOutcome, decide, text
from agentic_forge.domain.intake.intake_input import IntakeInput

DEFAULT = IntakeInput(
    "issues", "labeled", "me/app", "alice", "User", "7", False, "forge", (), "my-forge[bot]", "run-1-1"
)


def changed(**changes: object) -> IntakeInput:
    values = DEFAULT.__dict__ | changes
    if "issue_labels" in values:
        values["issue_labels"] = tuple(values["issue_labels"])
    return IntakeInput(**values)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("input", "expected"),
    [
        pytest.param(changed(label="forge"), "dispatch", id="N109"),
        pytest.param(changed(label="ready-for-dev"), "dispatch", id="N110"),
        pytest.param(changed(label="retry", issue_labels=("forge", "blocked")), "dispatch", id="N111"),
        pytest.param(changed(label="retry", issue_labels=("blocked",)), "ignore label is not on a request", id="N112"),
        pytest.param(changed(label="bug"), "ignore label not handled", id="N113"),
        pytest.param(changed(label="forge:claude"), "ignore label not handled", id="N114"),
        pytest.param(changed(label="not-forge"), "ignore label not handled", id="N115"),
        pytest.param(changed(label="forge "), "ignore label not handled", id="N116"),
        pytest.param(changed(label="Forge"), "ignore label not handled", id="N117"),
        pytest.param(changed(label=""), "ignore label not handled", id="N118"),
        pytest.param(changed(action="opened"), "ignore event not handled", id="N119"),
        pytest.param(changed(action="unlabeled"), "ignore event not handled", id="N120"),
        pytest.param(
            changed(event_name="issue_comment", action="edited", issue_labels=("forge",)),
            "ignore event not handled",
            id="N121",
        ),
        pytest.param(changed(event_name="push", action="labeled"), "ignore event not handled", id="N122"),
        pytest.param(changed(event_name="", action="labeled"), "ignore event not handled", id="N123"),
        pytest.param(
            changed(event_name="issue_comment", action="created", issue_labels=("forge",)),
            "ignore event not handled",
            id="N124",
        ),
        pytest.param(
            changed(label="clarified", issue_labels=("bug", "forge", "needs-clarification")), "dispatch", id="N125"
        ),
        pytest.param(changed(label="clarified", issue_labels=("bug",)), "ignore label is not on a request", id="N126"),
        pytest.param(
            changed(label="clarified", issue_labels=("forge:claude",)), "ignore label is not on a request", id="N127"
        ),
        pytest.param(
            changed(label="clarified", issue_labels=("not-forge",)), "ignore label is not on a request", id="N128"
        ),
        pytest.param(
            changed(label="clarified", issue_labels=("forge",), is_pull_request=True), "ignore pull request", id="N129"
        ),
        pytest.param(changed(is_pull_request=True), "ignore pull request", id="N130"),
        pytest.param(changed(sender_type="Bot"), "ignore sender is a bot", id="N131"),
        pytest.param(changed(sender="someone[bot]"), "ignore sender is a bot", id="N132"),
        pytest.param(changed(sender="MY-FORGE[bot]"), "ignore sender is a bot", id="N133"),
        pytest.param(changed(sender="forgebot", bot_login="forgebot"), "ignore sender is a bot", id="N134"),
        pytest.param(changed(sender="x[bot]"), "ignore sender is a bot", id="N135"),
        pytest.param(changed(sender="a[b]"), "ignore malformed sender", id="N136"),
        pytest.param(changed(repo="other/repo"), "dispatch", id="N137"),
        pytest.param(changed(repo="ME/APP"), "dispatch", id="N138"),
        pytest.param(changed(repo="app"), "ignore malformed target", id="N139"),
        pytest.param(changed(repo="me/app/extra"), "ignore malformed target", id="N140"),
        pytest.param(changed(repo="me/a pp"), "ignore malformed target", id="N141"),
        pytest.param(changed(repo="/app"), "ignore malformed target", id="N142"),
        pytest.param(changed(repo="me/"), "ignore malformed target", id="N143"),
        pytest.param(changed(repo="me/app;x"), "ignore malformed target", id="N144"),
        pytest.param(changed(repo="me/app\n"), "ignore malformed target", id="N145"),
        pytest.param(changed(issue="abc"), "ignore malformed issue number", id="N146"),
        pytest.param(changed(issue="0"), "ignore malformed issue number", id="N147"),
        pytest.param(changed(issue="007"), "ignore malformed issue number", id="N148"),
        pytest.param(changed(issue="-1"), "ignore malformed issue number", id="N149"),
        pytest.param(changed(issue=""), "ignore malformed issue number", id="N150"),
        pytest.param(changed(issue="1 2"), "ignore malformed issue number", id="N151"),
        pytest.param(changed(issue="7.5"), "ignore malformed issue number", id="N152"),
        pytest.param(changed(issue="7\n"), "ignore malformed issue number", id="N153"),
        pytest.param(changed(issue="99999999999999999999"), "ignore malformed issue number", id="N154"),
        pytest.param(changed(sender="a b"), "ignore malformed sender", id="N155"),
        pytest.param(changed(sender='a"b'), "ignore malformed sender", id="N156"),
        pytest.param(changed(sender="x$(touch /tmp/x)"), "ignore malformed sender", id="N157"),
        pytest.param(changed(sender="x`touch /tmp/x`"), "ignore malformed sender", id="N158"),
        pytest.param(changed(sender="a\nb"), "ignore malformed sender", id="N159"),
        pytest.param(changed(sender="a;b"), "ignore malformed sender", id="N160"),
        pytest.param(changed(sender=""), "ignore malformed sender", id="N161"),
        pytest.param(changed(sender="alice\n"), "ignore malformed sender", id="N162"),
        pytest.param(
            changed(delivery="run-9-2"),
            (
                'dispatch {"event":"issues","action":"labeled","target":"me/app","issue":7,'
                '"sender":"alice","delivery":"run-9-2","label":"forge"}'
            ),
            id="N163",
        ),
        pytest.param(
            changed(label="clarified", issue_labels=("forge",), sender="bob", repo="Me/App"),
            (
                'dispatch {"event":"issues","action":"labeled","target":"Me/App","issue":7,'
                '"sender":"bob","delivery":"run-1-1","label":"clarified"}'
            ),
            id="N164",
        ),
        pytest.param(changed(issue="9223372036854775807"), "dispatch", id="N181"),
    ],
)
def test_translated_cases(input: IntakeInput, expected: str) -> None:
    decision = decide(input)
    if expected == "dispatch":
        assert decision.outcome is IntakeOutcome.DISPATCH
    elif expected.startswith("ignore "):
        assert "ignore " + text(decision.reason) == expected
    else:
        from agentic_forge.entrypoints.intake import render

        assert (
            render(
                execute(
                    IntakeEvent(
                        input.event_name,
                        input.action,
                        input.repo,
                        input.sender,
                        input.sender_type,
                        input.issue,
                        input.is_pull_request,
                        input.label,
                        input.issue_labels,
                        input.bot_login,
                        input.delivery,
                    )
                )
            )
            == expected
        )


def test_null_input_is_ignored() -> None:
    assert decide(None).reason is IntakeIgnoreReason.EVENT_NOT_HANDLED


def test_invariant_lower_and_64_bit_boundary() -> None:
    assert decide(changed(issue="9223372036854775808")).reason is IntakeIgnoreReason.MALFORMED_ISSUE_NUMBER
    assert decide(changed(sender="İ")).reason is IntakeIgnoreReason.MALFORMED_SENDER
