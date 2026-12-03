"""Translations of DecideHumanEventTests.cs (all facts and theory cases)."""

import pytest
from fakes.fake_github_reader import FakeGitHubReader

from agentic_forge.application.ports.issue_comment import IssueComment
from agentic_forge.application.ports.pull_request_info import PullRequestInfo
from agentic_forge.application.ports.request_ref import RequestRef
from agentic_forge.application.requests.decide_human_event import DecideHumanEvent
from agentic_forge.application.requests.human_event import HumanEvent
from agentic_forge.application.requests.human_event_verdict import HumanEventVerdict
from agentic_forge.domain.approval.writer_facts import WriterFacts
from agentic_forge.domain.workflow.human_route import HumanRoute
from agentic_forge.domain.workflow.outcome import Outcome
from agentic_forge.domain.workflow.reason import Reason
from agentic_forge.domain.workflow.result_thread import ResultThread
from agentic_forge.domain.workflow.stage import Stage
from agentic_forge.domain.workflow.state_effect import StateEffect
from agentic_forge.domain.workflow.state_label import StateLabel
from agentic_forge.domain.workflow.transition import Transition

BOT, HUMAN, ISSUE, PLAN_PR = "forge[bot]", "alice", 12, 7
REQUEST = RequestRef("o/r", ISSUE)


def result(role: str, status: str, time: str, author: str | None = BOT) -> IssueComment:
    return IssueComment(author, f"2026-12-01T{time}:00Z", f"## {role} result: {status}\n\n```json\n{{}}\n```\n")


def context() -> tuple[FakeGitHubReader, DecideHumanEvent]:
    github = FakeGitHubReader()
    github.writers[HUMAN] = WriterFacts(HUMAN, "User", "write")
    return github, DecideHumanEvent(github, BOT)


def decide(
    use_case: DecideHumanEvent, label: str, sender: str = HUMAN, confirmed: bool = True, action: str = "issues/labeled"
):
    return use_case.execute(REQUEST, HumanEvent(action, label, sender, confirmed))


@pytest.mark.parametrize(
    "action,label",
    [
        ("issues/opened", "forge"),
        ("issue_comment/created", "clarified"),
        ("issues/labeled", "bug"),
        ("issues/labeled", "needs-clarification"),
        ("issues/labeled", "Forge"),
    ],
)
def test_an_event_that_is_not_a_labeled_human_label_is_ignored_and_nothing_is_read(action: str, label: str) -> None:
    github, use_case = context()
    github.labels.add("forge")
    outcome = decide(use_case, label, action=action)
    assert outcome.is_ignored and outcome.ignored_reason is Reason.NOT_A_HUMAN_EVENT
    assert outcome.next is None and outcome.consumed_label is None and github.calls == []


def test_an_unconfirmed_label_event_is_ignored_before_the_sender_is_read() -> None:
    github, use_case = context()
    github.labels.add("forge")
    outcome = decide(use_case, "forge", confirmed=False)
    assert outcome.ignored_reason is Reason.LABEL_NOT_CONFIRMED and outcome.next is None and github.calls == []


@pytest.mark.parametrize(
    "account_type,permission",
    [
        ("Bot", "write"),
        ("User", "read"),
        ("User", "triage"),
        ("User", "maintain"),
        ("User", None),
        (None, "write"),
    ],
)
def test_unauthorised_sender_is_ignored_and_request_is_not_read(
    account_type: str | None, permission: str | None
) -> None:
    github, use_case = context()
    github.labels.update(("forge", "needs-clarification"))
    github.writers[HUMAN] = WriterFacts(HUMAN, account_type, permission)
    outcome = decide(use_case, "clarified")
    assert outcome.is_ignored and outcome.ignored_reason is Reason.SENDER_NOT_AUTHORISED
    assert outcome.consumed_label is None and outcome.next is None and github.calls == ["get_writer"]


def test_sender_lookup_failure_is_ignored() -> None:
    _, use_case = context()
    outcome = decide(use_case, "forge", sender="unknown")
    assert outcome.ignored_reason is Reason.SENDER_NOT_AUTHORISED and outcome.next is None


@pytest.mark.parametrize("permission", ["admin", "write"])
def test_admin_or_writer_is_accepted(permission: str) -> None:
    github, use_case = context()
    github.writers[HUMAN] = WriterFacts(HUMAN, "User", permission)
    github.labels.add("forge")
    assert decide(use_case, "forge").verdict is HumanEventVerdict.DECIDED


@pytest.mark.parametrize(
    "label,route,consumed",
    [
        ("ready-for-dev", HumanRoute.APPROVE, None),
        ("retry", HumanRoute.RETRY, "retry"),
    ],
)
def test_approval_and_retry_are_left_to_their_own_use_cases(label, route, consumed) -> None:
    github, use_case = context()
    github.labels.update(("forge", "blocked"))
    outcome = decide(use_case, label)
    assert outcome.verdict is HumanEventVerdict.OTHER_ROUTE and outcome.route is route
    assert outcome.consumed_label == consumed and outcome.next is None and not outcome.is_ignored


def test_forge_on_a_fresh_request_dispatches_ba() -> None:
    github, use_case = context()
    github.labels.add("forge")
    outcome = decide(use_case, "forge")
    assert outcome.verdict is HumanEventVerdict.DECIDED and outcome.route is HumanRoute.START_REQUEST
    assert outcome.consumed_label is None
    assert outcome.next == Transition(
        Outcome.DISPATCH, dispatch=Stage.BA, thread=ResultThread.ISSUE, state=StateEffect.clear(), ensure_labels=True
    )


def test_forge_with_label_gone_is_ignored() -> None:
    _, use_case = context()
    outcome = decide(use_case, "forge")
    assert outcome.is_ignored and outcome.ignored_reason is Reason.FORGE_LABEL_GONE and outcome.next is None


@pytest.mark.parametrize("state", ["needs-clarification", "planning", "spec-review", "needs-review"])
def test_forge_on_request_in_progress_is_ignored(state: str) -> None:
    github, use_case = context()
    github.labels.update(("forge", state))
    outcome = decide(use_case, "forge")
    assert outcome.is_ignored and outcome.ignored_reason is Reason.IN_PROGRESS and outcome.next is None


def test_blocked_request_is_not_in_progress_and_is_started_again() -> None:
    github, use_case = context()
    github.labels.update(("forge", "blocked", "ready-for-dev"))
    assert decide(use_case, "forge").next.dispatch is Stage.BA


def test_clarified_after_ba_question_resumes_ba_and_consumes_signal() -> None:
    github, use_case = context()
    github.labels.update(("forge", "needs-clarification", "clarified"))
    github.comments[ISSUE] = [result("BA", "needs-clarification", "08:00")]
    outcome = decide(use_case, "clarified")
    assert outcome.verdict is HumanEventVerdict.DECIDED and outcome.route is HumanRoute.RESUME
    assert outcome.consumed_label == "clarified"
    assert outcome.next == Transition.send(
        Stage.BA, ResultThread.ISSUE, StateEffect.remove(StateLabel.NEEDS_CLARIFICATION)
    )


def test_clarified_after_planner_question_resumes_planner_on_plan_pr() -> None:
    github, use_case = context()
    github.labels.update(("forge", "needs-clarification", "clarified"))
    github.plan_pull_request = PullRequestInfo(PLAN_PR, "abc")
    github.comments[ISSUE] = [result("BA", "complete", "08:00")]
    github.comments[PLAN_PR] = [result("Planner", "needs-clarification", "08:30")]
    assert decide(use_case, "clarified").next == Transition.send(
        Stage.PLANNER, ResultThread.PLAN_PULL_REQUEST, StateEffect.set_(StateLabel.PLANNING)
    )


def test_planner_resumes_on_issue_without_plan_pr() -> None:
    github, use_case = context()
    github.labels.add("needs-clarification")
    github.comments[ISSUE] = [result("BA", "complete", "08:00"), result("Planner", "needs-clarification", "08:30")]
    assert decide(use_case, "clarified").next == Transition.send(
        Stage.PLANNER, ResultThread.ISSUE, StateEffect.set_(StateLabel.PLANNING)
    )


@pytest.mark.parametrize(
    "comments",
    [
        [result("Planner", "ready-for-review", "08:00"), result("BA", "needs-clarification", "09:00")],
        [result("BA", "complete", "08:00"), result("Planner", "needs-clarification", "08:00")],
        [],
    ],
)
def test_resume_uses_latest_bot_results_and_defaults_to_ba(comments: list[IssueComment]) -> None:
    github, use_case = context()
    github.labels.add("needs-clarification")
    github.comments[ISSUE] = comments
    assert decide(use_case, "clarified").next.dispatch is Stage.BA


def test_clarified_when_not_waiting_is_ignored_but_consumed() -> None:
    github, use_case = context()
    github.labels.update(("forge", "planning", "clarified"))
    outcome = decide(use_case, "clarified")
    assert outcome.is_ignored and outcome.ignored_reason is Reason.NOT_WAITING_FOR_CLARIFICATION
    assert outcome.consumed_label == "clarified" and outcome.next is None


def test_repeated_clarified_after_resume_changes_nothing() -> None:
    github, use_case = context()
    github.labels.update(("forge", "planning"))
    github.comments[ISSUE] = [result("BA", "needs-clarification", "08:00")]
    outcome = decide(use_case, "clarified")
    assert outcome.ignored_reason is Reason.NOT_WAITING_FOR_CLARIFICATION and outcome.next is None


def test_constructor_null_guards_and_port_errors_propagate() -> None:
    github, use_case = context()
    with pytest.raises(TypeError):
        DecideHumanEvent(None, BOT)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        DecideHumanEvent(github, None)  # type: ignore[arg-type]
    for request, event in ((None, HumanEvent("issues/labeled", "forge", HUMAN, True)), (REQUEST, None)):
        with pytest.raises(TypeError):
            use_case.execute(request, event)  # type: ignore[arg-type]

    error = LookupError("writer lookup failed")

    class RaisingReader(FakeGitHubReader):
        def get_writer(self, repository: str, login: str) -> WriterFacts:
            raise error

    with pytest.raises(LookupError) as raised:
        DecideHumanEvent(RaisingReader(), BOT).execute(REQUEST, HumanEvent("issues/labeled", "forge", HUMAN, True))
    assert raised.value is error


@pytest.mark.parametrize(
    "comments",
    [
        [
            result("BA", "needs-clarification", "08:00"),
            result("Planner", "needs-clarification", "09:00", "mallory"),
            result("Planner", "needs-clarification", "09:30", None),
        ],
        [
            result("BA", "needs-clarification", "08:00"),
            IssueComment(BOT, "2026-12-01T09:00:00Z", "quoting\n## Planner result: needs-clarification"),
            result("Planner", "needs-clarification", "09:30", "forge[bot]x"),
        ],
    ],
)
def test_untrusted_or_nonprefix_comments_do_not_change_resume_stage(comments: list[IssueComment]) -> None:
    github, use_case = context()
    github.labels.add("needs-clarification")
    github.comments[ISSUE] = comments
    assert decide(use_case, "clarified").next.dispatch is Stage.BA
