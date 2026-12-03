"""Translations of DecideAfterAgentRunTests.cs (all facts and theory cases)."""

import pytest
from fakes.fake_github_reader import FakeGitHubReader
from fakes.fake_result_reader import FakeResultReader
from fakes.fake_workflow_runs_for_agent_run import FakeWorkflowRunsForAgentRun

from agentic_forge.application.ports.issue_comment import IssueComment
from agentic_forge.application.ports.pull_request_info import PullRequestInfo
from agentic_forge.application.ports.request_ref import RequestRef
from agentic_forge.application.ports.workflow_run_info import WorkflowRunInfo
from agentic_forge.application.requests.decide_after_agent_run import DecideAfterAgentRun
from agentic_forge.domain.workflow.agent_status import AgentStatus
from agentic_forge.domain.workflow.outcome import Outcome
from agentic_forge.domain.workflow.reason import Reason
from agentic_forge.domain.workflow.result_thread import ResultThread
from agentic_forge.domain.workflow.stage import Stage
from agentic_forge.domain.workflow.state_label import StateLabel

BOT, ISSUE, PLAN_PR, RUN_ID, STARTED = "forge[bot]", 12, 7, 99, "2026-12-01T09:00:00Z"
REQUEST = RequestRef("o/r", ISSUE)


def result(role: str, status: str, time: str, author: str | None = BOT) -> IssueComment:
    return IssueComment(author, f"2026-12-01T{time}:00Z", f"## {role} result: {status}\n\n```json\n{{}}\n```\n")


def context():
    github, runs, reader = FakeGitHubReader(), FakeWorkflowRunsForAgentRun(), FakeResultReader()
    runs.runs[RUN_ID] = WorkflowRunInfo(RUN_ID, "completed", "success", STARTED)
    return github, runs, reader, DecideAfterAgentRun(github, runs, reader, BOT)


def decide(use_case, stage: Stage, run_id: int = RUN_ID):
    return use_case.execute(REQUEST, stage, run_id)


@pytest.mark.parametrize(
    "stage,status,plan,outcome,dispatch,label,remove,questions",
    [
        (Stage.BA, "complete", False, Outcome.DISPATCH, Stage.PLANNER, StateLabel.PLANNING, False, False),
        (Stage.PLANNER, "ready-for-review", True, Outcome.HOLD, None, StateLabel.SPEC_REVIEW, True, False),
        (Stage.CODER, "ready-for-review", True, Outcome.REVIEW, None, None, False, False),
        (Stage.REVIEWER, "pass", True, Outcome.HOLD, None, StateLabel.NEEDS_REVIEW, False, False),
        (Stage.REVIEWER, "changes-requested", True, Outcome.DISPATCH, Stage.PLANNER, StateLabel.PLANNING, True, False),
        (Stage.BA, "needs-clarification", False, Outcome.HOLD, None, StateLabel.NEEDS_CLARIFICATION, False, True),
        (Stage.PLANNER, "needs-clarification", False, Outcome.HOLD, None, StateLabel.NEEDS_CLARIFICATION, False, True),
    ],
)
def test_fresh_result_decides_next_transition(stage, status, plan, outcome, dispatch, label, remove, questions) -> None:
    github, _, _, use_case = context()
    github.comments[ISSUE] = [result("BA" if stage is Stage.BA else stage.name.title(), status, "09:05")]
    if plan:
        github.plan_pull_request = PullRequestInfo(PLAN_PR, "abc")
    transition = decide(use_case, stage).transition
    assert transition.outcome is outcome and transition.dispatch is dispatch
    assert transition.state.label is label and transition.remove_ready_for_dev is remove
    assert transition.post_clarification_questions is questions


def test_reviewer_changes_go_back_to_planner_on_plan_pr() -> None:
    github, _, _, use_case = context()
    github.comments[ISSUE] = [result("Reviewer", "changes-requested", "09:05")]
    assert decide(use_case, Stage.REVIEWER).transition.thread is ResultThread.PLAN_PULL_REQUEST


def test_result_on_plan_pr_is_read() -> None:
    github, _, _, use_case = context()
    github.plan_pull_request = PullRequestInfo(PLAN_PR, "abc")
    github.comments[PLAN_PR] = [result("Coder", "ready-for-review", "09:05")]
    assert decide(use_case, Stage.CODER).transition.outcome is Outcome.REVIEW


@pytest.mark.parametrize("conclusion", ["failure", "cancelled", "timed_out", ""])
def test_run_that_did_not_succeed_blocks(conclusion: str) -> None:
    github, runs, _, use_case = context()
    runs.runs[RUN_ID] = WorkflowRunInfo(RUN_ID, "completed", conclusion, STARTED)
    github.comments[ISSUE] = [result("BA", "complete", "09:05")]
    assert decide(use_case, Stage.BA).transition.reason is Reason.RUN_ENDED


@pytest.mark.parametrize(
    "run",
    [
        None,
        WorkflowRunInfo(RUN_ID, "in_progress", "success", STARTED),
        WorkflowRunInfo(RUN_ID, "completed", "success", None),
        WorkflowRunInfo(RUN_ID, "completed", "success", ""),
    ],
)
def test_unusable_run_never_counts_as_success(run) -> None:
    github, runs, _, use_case = context()
    if run is None:
        runs.runs.clear()
    else:
        runs.runs[RUN_ID] = run
    github.comments[ISSUE] = [result("BA", "complete", "09:05")]
    decision = decide(use_case, Stage.BA)
    assert decision.facts.conclusion == "" and decision.transition.reason is Reason.RUN_ENDED


@pytest.mark.parametrize(
    "comment", [None, result("Planner", "ready-for-review", "09:05"), result("BA", "complete", "08:59")]
)
def test_missing_other_stage_or_stale_result_blocks(comment) -> None:
    github, _, _, use_case = context()
    if comment is not None:
        github.comments[ISSUE] = [comment]
    assert decide(use_case, Stage.BA).transition.reason is Reason.NO_RESULT


def test_result_at_exact_run_start_is_fresh() -> None:
    github, _, _, use_case = context()
    github.comments[ISSUE] = [IssueComment(BOT, STARTED, "## BA result: complete")]
    assert decide(use_case, Stage.BA).transition.outcome is Outcome.DISPATCH


def test_impostor_result_is_ignored_and_never_parsed() -> None:
    github, _, reader, use_case = context()
    github.comments[ISSUE] = [result("BA", "complete", "09:05", "mallory"), result("BA", "complete", "09:06", None)]
    assert decide(use_case, Stage.BA).transition.reason is Reason.NO_RESULT
    assert reader.reads == []


def test_impostor_cannot_mask_stale_bot_result_or_replace_newer_blocked_bot_result() -> None:
    github, _, _, use_case = context()
    github.comments[ISSUE] = [result("BA", "complete", "08:00"), result("BA", "complete", "09:05", "mallory")]
    assert decide(use_case, Stage.BA).transition.reason is Reason.NO_RESULT
    github.comments[ISSUE] = [result("BA", "blocked", "09:05"), result("BA", "complete", "09:06", "mallory")]
    assert decide(use_case, Stage.BA).transition.reason is Reason.AGENT_BLOCKED


@pytest.mark.parametrize(
    "body,override,status,reason",
    [
        ("## BA result: complete\nMALFORMED", None, "", Reason.UNKNOWN_STATUS),
        ("## BA result: complete", "planner", "", Reason.UNKNOWN_STATUS),
        ("## Coder result: shipped", None, "shipped", Reason.UNKNOWN_STATUS),
        ("## BA result: pass", None, "pass", Reason.UNKNOWN_STATUS),
    ],
)
def test_unreadable_disagreeing_or_unknown_status_blocks(body, override, status, reason) -> None:
    github, _, reader, use_case = context()
    reader.agent_override = override
    github.comments[ISSUE] = [IssueComment(BOT, "2026-12-01T09:05:00Z", body)]
    assert decide(use_case, Stage.BA if "Coder" not in body else Stage.CODER).transition.reason is reason


def test_blocked_agent_and_planner_without_pr_block() -> None:
    github, _, _, use_case = context()
    github.comments[ISSUE] = [result("Coder", "blocked", "09:05")]
    transition = decide(use_case, Stage.CODER).transition
    assert transition.reason is Reason.AGENT_BLOCKED and transition.state.label is StateLabel.BLOCKED
    github.comments[ISSUE] = [result("Planner", "ready-for-review", "09:05")]
    assert decide(use_case, Stage.PLANNER).transition.reason is Reason.NO_PULL_REQUEST


def test_repeated_decision_and_facts_are_stable() -> None:
    github, _, _, use_case = context()
    github.comments[ISSUE] = [result("BA", "blocked", "09:01"), result("BA", "complete", "09:05")]
    first, second = decide(use_case, Stage.BA), decide(use_case, Stage.BA)
    assert first == second and first.facts.conclusion == "success" and first.facts.run_started_at == STARTED
    assert first.facts.latest.status is AgentStatus.COMPLETE and not first.facts.plan_pr_exists


def test_constructor_and_request_null_guards_and_port_errors_propagate() -> None:
    github, runs, reader, use_case = context()
    for values in (
        (None, runs, reader, BOT),
        (github, None, reader, BOT),
        (github, runs, None, BOT),
        (github, runs, reader, None),
    ):
        with pytest.raises(TypeError):
            DecideAfterAgentRun(*values)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        use_case.execute(None, Stage.BA, RUN_ID)  # type: ignore[arg-type]

    error = LookupError("run lookup failed")

    class RaisingRuns(FakeWorkflowRunsForAgentRun):
        def get_run(self, run_id: int) -> WorkflowRunInfo | None:
            raise error

    with pytest.raises(LookupError) as raised:
        DecideAfterAgentRun(github, RaisingRuns(), reader, BOT).execute(REQUEST, Stage.BA, RUN_ID)
    assert raised.value is error
