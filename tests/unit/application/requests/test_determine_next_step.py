"""Translations of DetermineNextStepTests.cs (all facts and theory cases)."""

import pytest
from fakes.fake_github_reader import FakeGitHubReader
from fakes.fake_result_reader import FakeResultReader

from agentic_forge.application.ports.issue_comment import IssueComment
from agentic_forge.application.ports.pull_request_info import PullRequestInfo
from agentic_forge.application.ports.request_ref import RequestRef
from agentic_forge.application.requests.determine_next_step import DetermineNextStep
from agentic_forge.domain.workflow.agent_status import AgentStatus
from agentic_forge.domain.workflow.outcome import Outcome
from agentic_forge.domain.workflow.reason import Reason
from agentic_forge.domain.workflow.result_thread import ResultThread
from agentic_forge.domain.workflow.stage import Stage
from agentic_forge.domain.workflow.state_effect import StateEffect
from agentic_forge.domain.workflow.state_label import StateLabel
from agentic_forge.domain.workflow.transition import Transition

BOT, ISSUE, PLAN_PR = "forge[bot]", 12, 7
REQUEST = RequestRef("o/r", ISSUE)


def result(role: str, status: str, time: str, author: str | None = BOT) -> IssueComment:
    return IssueComment(author, f"2026-12-01T{time}:00Z", f"## {role} result: {status}\n\n```json\n{{}}\n```\n")


def context():
    github, reader = FakeGitHubReader(), FakeResultReader()
    return github, reader, DetermineNextStep(github, reader, BOT)


@pytest.mark.parametrize(
    "role,status,pr,ready,outcome,dispatch",
    [
        ("", "", False, False, Outcome.DISPATCH, Stage.BA),
        ("BA", "complete", False, False, Outcome.DISPATCH, Stage.PLANNER),
        ("Planner", "ready-for-review", True, True, Outcome.DISPATCH, Stage.CODER),
        ("Planner", "ready-for-review", True, False, Outcome.HOLD, None),
        ("Coder", "ready-for-review", True, True, Outcome.REVIEW, None),
        ("Reviewer", "changes-requested", True, True, Outcome.DISPATCH, Stage.PLANNER),
        ("Reviewer", "pass", True, True, Outcome.HOLD, None),
        ("Planner", "needs-clarification", True, False, Outcome.HOLD, None),
        ("Coder", "blocked", True, True, Outcome.DISPATCH, Stage.CODER),
    ],
)
def test_blocked_request_continues_from_newest_trusted_result(role, status, pr, ready, outcome, dispatch) -> None:
    github, _, use_case = context()
    github.labels.update(("forge", "blocked"))
    if ready:
        github.labels.add("ready-for-dev")
    if pr:
        github.plan_pull_request = PullRequestInfo(PLAN_PR, "abc")
    if role:
        github.comments[ISSUE] = [result(role, status, "09:00")]
    decision = use_case.execute(REQUEST)
    assert decision.transition.outcome is outcome and decision.transition.dispatch is dispatch
    assert decision.facts.plan_pr_exists is pr and decision.facts.ready_for_dev_present is ready


def test_planner_runs_on_plan_pull_request_once_it_exists() -> None:
    github, _, use_case = context()
    github.labels.update(("blocked", "ready-for-dev"))
    github.plan_pull_request = PullRequestInfo(PLAN_PR, "abc")
    github.comments[ISSUE] = [result("BA", "complete", "08:00")]
    github.comments[PLAN_PR] = [
        result("Planner", "ready-for-review", "08:10"),
        result("Coder", "ready-for-review", "08:20"),
        result("Reviewer", "changes-requested", "08:30"),
    ]
    assert use_case.execute(REQUEST).transition == Transition.send(
        Stage.PLANNER, ResultThread.PLAN_PULL_REQUEST, StateEffect.set_(StateLabel.PLANNING), True
    )


def test_issue_and_pr_results_are_ordered_by_time() -> None:
    github, _, use_case = context()
    github.labels.add("blocked")
    github.plan_pull_request = PullRequestInfo(PLAN_PR, "abc")
    github.comments[ISSUE] = [result("Planner", "ready-for-review", "10:00")]
    github.comments[PLAN_PR] = [result("BA", "complete", "09:00")]
    assert use_case.execute(REQUEST).transition == Transition.hold(StateEffect.set_(StateLabel.SPEC_REVIEW))


@pytest.mark.parametrize("labels", [("forge",), ("forge", "planning"), ("forge", "spec-review", "ready-for-dev")])
def test_unblocked_request_is_ignored(labels: tuple[str, ...]) -> None:
    github, _, use_case = context()
    github.labels.update(labels)
    github.comments[ISSUE] = [result("BA", "complete", "09:00")]
    assert use_case.execute(REQUEST).transition == Transition.ignore(Reason.NOT_BLOCKED)


def test_state_labels_are_read_from_exact_names() -> None:
    github, _, use_case = context()
    github.labels.update(("blocked", "needs-review", "unrelated"))
    assert use_case.execute(REQUEST).facts.present_state_labels == frozenset(
        {StateLabel.BLOCKED, StateLabel.NEEDS_REVIEW}
    )


@pytest.mark.parametrize("author", ["alice", "forge[bot]-impostor", "FORGE[BOT]", None])
def test_non_bot_result_is_ignored_and_never_read(author: str | None) -> None:
    github, reader, use_case = context()
    github.labels.add("blocked")
    github.comments[ISSUE] = [result("BA", "complete", "09:00", author)]
    decision = use_case.execute(REQUEST)
    assert decision.transition == Transition.send(Stage.BA, ResultThread.ISSUE, StateEffect.clear())
    assert decision.facts.newest is None and reader.reads == []


def test_newer_impostor_cannot_outrank_bot_and_plain_bot_comment_is_not_read() -> None:
    github, reader, use_case = context()
    github.labels.add("blocked")
    github.comments[ISSUE] = [result("BA", "complete", "09:00"), result("Reviewer", "pass", "11:00", "mallory")]
    assert use_case.execute(REQUEST).transition.dispatch is Stage.PLANNER
    github.comments[ISSUE] = [IssueComment(BOT, "2026-12-01T09:00:00Z", "Questions above")]
    assert use_case.execute(REQUEST).facts.newest is None and reader.reads == [result("BA", "complete", "09:00").body]


def test_duplicate_and_repeated_decisions_are_idempotent() -> None:
    github, _, use_case = context()
    github.labels.add("blocked")
    comment = result("BA", "complete", "09:00")
    github.comments[ISSUE] = [comment]
    first = use_case.execute(REQUEST)
    second = use_case.execute(REQUEST)
    github.comments[ISSUE] = [comment, comment]
    third = use_case.execute(REQUEST)
    assert first == second and first.transition == third.transition


@pytest.mark.parametrize("body", ["## Planner result: ready-for-review\nMALFORMED"])
def test_refused_newest_result_blocks(body: str) -> None:
    github, _, use_case = context()
    github.labels.add("blocked")
    github.comments[ISSUE] = [result("BA", "complete", "08:00"), IssueComment(BOT, "2026-12-01T09:00:00Z", body)]
    decision = use_case.execute(REQUEST)
    assert decision.transition == Transition.block(Reason.NO_STAGE_TO_CONTINUE)
    assert decision.facts.newest.status is AgentStatus.UNKNOWN


def test_block_mismatch_unknown_status_and_coder_without_pr_block() -> None:
    github, reader, use_case = context()
    github.labels.update(("blocked", "ready-for-dev"))
    github.comments[ISSUE] = [result("Reviewer", "pass", "09:00")]
    reader.agent_override = "coder"
    assert use_case.execute(REQUEST).transition.reason is Reason.NO_STAGE_TO_CONTINUE
    reader.agent_override = None
    github.comments[ISSUE] = [result("Coder", "complete", "09:00")]
    assert use_case.execute(REQUEST).transition.reason is Reason.NO_STAGE_TO_CONTINUE
    github.comments[ISSUE] = [
        result("BA", "complete", "08:00"),
        result("Planner", "ready-for-review", "08:10"),
        result("Coder", "ready-for-review", "08:20"),
    ]
    assert use_case.execute(REQUEST).transition.reason is Reason.NO_PLAN_PULL_REQUEST_FOR_REVIEW


def test_empty_unblocked_request_does_nothing_and_only_bot_candidates_are_read() -> None:
    github, reader, use_case = context()
    empty = use_case.execute(REQUEST)
    assert empty.transition == Transition.ignore(Reason.NOT_BLOCKED) and not empty.facts.present_state_labels
    github.labels.add("blocked")
    github.comments[ISSUE] = [
        result("BA", "complete", "08:00", "alice"),
        result("Planner", "ready-for-review", "09:00"),
        IssueComment(BOT, "2026-12-01T09:30:00Z", "plain comment"),
    ]
    use_case.execute(REQUEST)
    assert len(reader.reads) == 1 and reader.reads[0].startswith("## Planner result:")


def test_constructor_and_request_null_guards_and_port_errors_propagate() -> None:
    github, reader, use_case = context()
    for values in ((None, reader, BOT), (github, None, BOT), (github, reader, None)):
        with pytest.raises(TypeError):
            DetermineNextStep(*values)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        use_case.execute(None)  # type: ignore[arg-type]

    error = LookupError("labels lookup failed")

    class RaisingReader(FakeGitHubReader):
        def get_labels(self, request: RequestRef) -> set[str]:
            raise error

    with pytest.raises(LookupError) as raised:
        DetermineNextStep(RaisingReader(), reader, BOT).execute(REQUEST)
    assert raised.value is error
