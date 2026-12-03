"""ReviewGate cases translated from PathRulesTests.cs:192-206."""

from collections.abc import Callable

import pytest

from agentic_forge.domain.paths.path_scope import PathScope
from agentic_forge.domain.paths.review_facts import ReviewFacts
from agentic_forge.domain.paths.review_gate import evaluate
from agentic_forge.domain.paths.sensitive_paths import SensitivePaths
from agentic_forge.domain.workflow.outcome import Outcome
from agentic_forge.domain.workflow.reason import Reason
from agentic_forge.domain.workflow.result_thread import ResultThread
from agentic_forge.domain.workflow.stage import Stage


@pytest.mark.parametrize(
    ("changed", "approved", "issue", "sensitive", "outcome", "reason", "files"),
    [
        pytest.param(None, ("src",), "12", None, Outcome.BLOCKED, Reason.FILES_UNREADABLE, (), id="changed-unreadable"),
        pytest.param(
            ("src/a.cs",), None, "12", None, Outcome.BLOCKED, Reason.PLAN_UNREADABLE, (), id="plan-unreadable"
        ),
        pytest.param(
            ("lib/x.cs",), ("src",), "12", None, Outcome.BLOCKED, Reason.OUT_OF_SCOPE, ("lib/x.cs",), id="out-of-scope"
        ),
        pytest.param(
            ("infra/x",),
            ("src",),
            "12",
            "infra/",
            Outcome.BLOCKED,
            Reason.OUT_OF_SCOPE,
            ("infra/x",),
            id="scope-precedes-sensitive",
        ),
        pytest.param(
            ("src/auth/x",),
            ("src/",),
            "12",
            "src/auth/",
            Outcome.BLOCKED,
            Reason.UNAPPROVED_SENSITIVE,
            ("src/auth/x",),
            id="sensitive-undeclared",
        ),
        pytest.param(
            ("src/auth/x",),
            ("src/auth",),
            "12",
            "src/auth/",
            Outcome.DISPATCH,
            Reason.NONE,
            (),
            id="sensitive-declared",
        ),
        pytest.param(("src/a.cs",), ("src",), "12", None, Outcome.DISPATCH, Reason.NONE, (), id="no-sensitive-config"),
    ],
)
def test_review_gate_checks_in_order_and_dispatches_only_when_all_pass(
    changed: tuple[str, ...] | None,
    approved: tuple[str, ...] | None,
    issue: str,
    sensitive: str | None,
    outcome: Outcome,
    reason: Reason,
    files: tuple[str, ...],
) -> None:
    decision = evaluate(ReviewFacts(changed, approved, issue, SensitivePaths(sensitive)))
    assert decision.next.outcome is outcome
    assert decision.next.reason is reason
    assert decision.files == files
    if outcome is Outcome.DISPATCH:
        assert decision.next.dispatch is Stage.REVIEWER
        assert decision.next.thread is ResultThread.PLAN_PULL_REQUEST


def _gate(
    changed: tuple[str, ...] | None,
    approved: tuple[str, ...] | None,
    *,
    issue: str = "12",
    sensitive: str | None = None,
):
    return evaluate(ReviewFacts(changed, approved, issue, SensitivePaths(sensitive)))


def _check(check: Callable[[], bool]) -> None:
    assert check()


@pytest.mark.parametrize(
    "check",
    [
        pytest.param(
            lambda: _gate(None, ("src",)).next.reason is Reason.FILES_UNREADABLE and _gate(None, ("src",)).files == (),
            id="E100",
        ),
        pytest.param(lambda: _gate(("src/a",), None).next.reason is Reason.PLAN_UNREADABLE, id="E101"),
        pytest.param(lambda: _gate(None, None).next.reason is Reason.FILES_UNREADABLE, id="E102"),
        pytest.param(
            lambda: (
                _gate(("src/a",), ("src",)).next.outcome is Outcome.DISPATCH and _gate(("src/a",), ("src",)).files == ()
            ),
            id="E103",
        ),
        pytest.param(
            lambda: _gate(("infra/x",), ("src",), sensitive="infra").next.reason is Reason.OUT_OF_SCOPE, id="E104"
        ),
        pytest.param(
            lambda: (
                _gate((".forge/requests/12/a", ".Forge/requests/12/a"), ("src",)).files == (".Forge/requests/12/a",)
            ),
            id="E105",
        ),
        pytest.param(lambda: PathScope.of((" ./src// ",), "12").violations(("./src/a.cs",)) == [], id="E106"),
        pytest.param(
            lambda: PathScope.of(("src/app",), "12").violations(("src/application/b.cs",)) == ["src/application/b.cs"],
            id="E107",
        ),
        pytest.param(
            lambda: PathScope.of(("src",), "12").violations(("bad/a", "bad/b")) == ["bad/a", "bad/b"], id="E108"
        ),
        pytest.param(lambda: PathScope.of(("src",), "12").violations(("src/../etc",)) == ["src/../etc"], id="E109"),
        pytest.param(
            lambda: PathScope.of(("src",), "12").violations((".forge/requests/13/a",)) == [".forge/requests/13/a"],
            id="E110",
        ),
        pytest.param(lambda: PathScope.of(("src",), "12").violations(("",)) == [""], id="E111"),
        pytest.param(
            lambda: PathScope.of(("", "./", "SRC/app/"), "12").violations(("src/app/a",)) == ["src/app/a"], id="E112"
        ),
        pytest.param(lambda: _gate((), ("src",)).next.outcome is Outcome.DISPATCH, id="E113"),
        pytest.param(
            lambda: _gate(("src/auth/a",), ("src/",), sensitive=None).next.outcome is Outcome.DISPATCH, id="E114"
        ),
        pytest.param(
            lambda: (
                _gate(("src/auth/a", "src/auth/b"), ("src/",), sensitive="src/auth").files
                == ("src/auth/a", "src/auth/b")
            ),
            id="E115",
        ),
        pytest.param(
            lambda: SensitivePaths("src/auth").unapproved(("src/auth/login.cs",), ("src/",)) == ["src/auth/login.cs"],
            id="E116",
        ),
        pytest.param(
            lambda: SensitivePaths("src/auth").unapproved(("src/auth/login.cs",), ("src/auth/",)) == [], id="E117"
        ),
        pytest.param(
            lambda: SensitivePaths("src/auth").unapproved(("src/../auth/x",), ()) == ["src/../auth/x"], id="E118"
        ),
    ],
)
def test_checklist_e100_e118(check: Callable[[], bool]) -> None:
    _check(check)
