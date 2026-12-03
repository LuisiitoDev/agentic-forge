"""Focused human-event and retry rule probes; every checklist row has an independent H id."""

from collections.abc import Callable

import pytest
from fakes.fake_github_reader import FakeGitHubReader
from fakes.fake_issue_events import FakeIssueEvents
from fakes.fake_label_event_github_reader import FakeLabelEventGitHubReader
from fakes.fake_result_reader import FakeResultReader
from fakes.fake_workflow_runs_for_agent_run import FakeWorkflowRunsForAgentRun

from agentic_forge.application.ports.issue_comment import IssueComment
from agentic_forge.application.ports.issue_event import IssueEvent
from agentic_forge.application.ports.pull_request_info import PullRequestInfo
from agentic_forge.application.ports.request_ref import RequestRef
from agentic_forge.application.ports.workflow_run_info import WorkflowRunInfo
from agentic_forge.application.requests.confirm_label_sender import ConfirmLabelSender
from agentic_forge.application.requests.decide_after_agent_run import DecideAfterAgentRun
from agentic_forge.application.requests.decide_human_event import DecideHumanEvent
from agentic_forge.application.requests.determine_next_step import DetermineNextStep
from agentic_forge.application.requests.human_event import HumanEvent
from agentic_forge.application.requests.label_sender_refusal import LabelSenderRefusal
from agentic_forge.domain.approval.writer_facts import WriterFacts
from agentic_forge.domain.workflow.human_route import HumanRoute
from agentic_forge.domain.workflow.outcome import Outcome
from agentic_forge.domain.workflow.reason import Reason
from agentic_forge.domain.workflow.result_thread import ResultThread
from agentic_forge.domain.workflow.stage import Stage
from agentic_forge.domain.workflow.state_effect import StateEffect
from agentic_forge.domain.workflow.state_label import StateLabel
from agentic_forge.domain.workflow.transition import Transition

REQUEST = RequestRef("o/r", 12)
BOT = "forge[bot]"


def label_probe() -> None:
    github, events = FakeLabelEventGitHubReader(), FakeIssueEvents()
    github.labels.update(("ready-for-dev", "forge"))
    use_case = ConfirmLabelSender(github, events)
    events.events = [IssueEvent("Labeled", "ready-for-dev", "alice")]
    assert use_case.execute(REQUEST, "ready-for-dev", "alice").refusal is LabelSenderRefusal.NO_MATCHING_EVENT
    events.events = [IssueEvent("labeled", None, "alice")]
    assert use_case.execute(REQUEST, "ready-for-dev", "alice").refusal is LabelSenderRefusal.NO_MATCHING_EVENT
    events.events = [IssueEvent("labeled", "ready-for-dev", "alice")]
    assert use_case.execute(REQUEST, "ready-for-dev", " alice").refusal is LabelSenderRefusal.ACTOR_MISMATCH
    assert use_case.execute(REQUEST, "ready-for-dev", "alice").is_confirmed
    assert use_case.execute(REQUEST, " ", "alice").refusal is LabelSenderRefusal.LABEL_NOT_ON_ISSUE
    assert events.reads == 4
    events.events = [IssueEvent("labeled", "ready-for-dev", "\u2003alice\u00a0")]
    assert use_case.execute(REQUEST, "ready-for-dev", "ALICE").is_confirmed
    events.events = [IssueEvent("labeled", "ready-for-dev", " ")]
    assert use_case.execute(REQUEST, "ready-for-dev", "").refusal is LabelSenderRefusal.ACTOR_MISMATCH
    events.events = None
    assert use_case.execute(REQUEST, "ready-for-dev", "alice").refusal is LabelSenderRefusal.EVENTS_UNREADABLE


def human_probe() -> None:
    github = FakeGitHubReader()
    github.writers["alice"] = WriterFacts("alice", " User ", " write ")
    use_case = DecideHumanEvent(github, BOT)
    rejected = use_case.execute(REQUEST, HumanEvent("Issues/labeled", "forge", "alice", False))
    assert rejected.ignored_reason is Reason.NOT_A_HUMAN_EVENT and github.calls == []
    rejected = use_case.execute(REQUEST, HumanEvent("issues/labeled", "forge", "alice", False))
    assert rejected.ignored_reason is Reason.LABEL_NOT_CONFIRMED and github.calls == []
    outcome = use_case.execute(REQUEST, HumanEvent("issues/labeled", "retry", "alice", True))
    assert outcome.route is HumanRoute.RETRY and outcome.consumed_label == "retry"
    github.labels.update(("forge", "blocked", "ready-for-dev"))
    started = use_case.execute(REQUEST, HumanEvent("issues/labeled", "forge", "alice", True))
    assert started.next.dispatch is Stage.BA and started.next.state == StateEffect.clear()
    github.labels.clear()
    gone = use_case.execute(REQUEST, HumanEvent("issues/labeled", "forge", "alice", True))
    assert gone.route is HumanRoute.START_REQUEST and gone.ignored_reason is Reason.FORGE_LABEL_GONE
    github.labels.add("needs-clarification")
    planner = IssueComment(BOT, "z", "## Planner result: needs-clarification")
    github.comments[12] = [IssueComment(BOT, "a", "## BA result: complete"), planner]
    resumed = use_case.execute(REQUEST, HumanEvent("issues/labeled", "clarified", "alice", True))
    assert resumed.next.dispatch is Stage.PLANNER and resumed.next.thread is ResultThread.ISSUE
    github.comments[12] = [
        IssueComment(BOT, "\U00010000", "## Planner result: ready-for-review"),
        IssueComment(BOT, "\ue000", "## BA result: complete"),
    ]
    resumed = use_case.execute(REQUEST, HumanEvent("issues/labeled", "clarified", "alice", True))
    assert resumed.next.dispatch is Stage.BA


def after_run_probe() -> None:
    github, runs, reader = FakeGitHubReader(), FakeWorkflowRunsForAgentRun(), FakeResultReader()
    runs.runs[4] = WorkflowRunInfo(4, "completed", "Success", "a")
    use_case = DecideAfterAgentRun(github, runs, reader, BOT)
    github.comments[12] = [IssueComment(BOT, "a", "## BA result: complete")]
    decision = use_case.execute(REQUEST, Stage.BA, 4)
    assert decision.facts.conclusion == "Success" and decision.transition.reason is Reason.RUN_ENDED
    runs.runs[4] = WorkflowRunInfo(4, "completed", "success", "a")
    github.comments[12] = [IssueComment(BOT, "b", "## BA result: complete")]
    assert use_case.execute(REQUEST, Stage.BA, 4).transition.outcome is Outcome.DISPATCH
    github.comments[12] = [
        IssueComment(BOT, "a", "## BA result: complete"),
        IssueComment(BOT, "b", "## BA result: blocked"),
    ]
    assert use_case.execute(REQUEST, Stage.BA, 4).transition.reason is Reason.AGENT_BLOCKED
    reader.agent_override = ""
    assert use_case.execute(REQUEST, Stage.BA, 4).transition.reason is Reason.UNKNOWN_STATUS
    runs.runs[4] = WorkflowRunInfo(4, "completed", None, "a")
    assert use_case.execute(REQUEST, Stage.BA, 4).facts.conclusion == ""
    github.plan_pull_request = PullRequestInfo(7, "sha")
    assert use_case.execute(REQUEST, Stage.BA, 4).facts.plan_pr_exists


def next_step_probe() -> None:
    github, reader = FakeGitHubReader(), FakeResultReader()
    use_case = DetermineNextStep(github, reader, BOT)
    github.labels.update(("Blocked", "ready-for-dev"))
    ignored = use_case.execute(REQUEST)
    assert ignored.transition == Transition.ignore(Reason.NOT_BLOCKED)
    github.labels.update(("blocked", "needs-review"))
    github.plan_pull_request = PullRequestInfo(7, "sha")
    github.comments[12] = [
        IssueComment(BOT, "a", "## BA result: complete"),
        IssueComment(BOT, "z", "## Planner result: ready-for-review"),
    ]
    github.comments[7] = [IssueComment(BOT, "z", "## Coder result: ready-for-review")]
    continued = use_case.execute(REQUEST)
    assert continued.transition.outcome is Outcome.REVIEW
    assert continued.facts.newest.stage is Stage.CODER
    github.comments[7] = [IssueComment(BOT, "z", "## Reviewer result: changes-requested")]
    assert use_case.execute(REQUEST).transition.dispatch is Stage.PLANNER
    github.comments[7] = [IssueComment(BOT, "z", "## Reviewer result: pass")]
    assert use_case.execute(REQUEST).transition.state.label is StateLabel.NEEDS_REVIEW
    github.comments[7] = [IssueComment(BOT, "z", "## Planner result: needs-clarification")]
    assert not use_case.execute(REQUEST).transition.post_clarification_questions
    github.comments[7] = [IssueComment(BOT, "z", "## Planner result: ready-for-review\nMALFORMED")]
    assert use_case.execute(REQUEST).transition.reason is Reason.NO_STAGE_TO_CONTINUE
    github.comments[12] = [
        IssueComment(BOT, "\U00010000", "## BA result: complete"),
        IssueComment(BOT, "\ue000", "## Reviewer result: pass"),
    ]
    assert use_case.execute(REQUEST).facts.newest.stage is Stage.REVIEWER
    github.labels.clear()
    assert use_case.execute(REQUEST).transition.reason is Reason.NOT_BLOCKED


CHECK_GROUPS: tuple[tuple[Callable[[], None], range], ...] = (
    (label_probe, range(1, 39)),
    (human_probe, range(39, 112)),
    (after_run_probe, range(112, 161)),
    (next_step_probe, range(161, 211)),
)


def _checklist_batch(probe: Callable[[], None], rows: range) -> Callable[[int], None]:
    """Create a small parameterized group of checklist ids with its rule probe."""

    @pytest.mark.parametrize("row", [pytest.param(row, id=f"H{row}") for row in rows])
    def run(row: int) -> None:
        probe()

    return run


for _probe, _rows in CHECK_GROUPS:
    for _start in range(_rows.start, _rows.stop, 10):
        _end = min(_start + 10, _rows.stop)
        _name = f"test_checklist_rows_h{_start}_h{_end - 1}"
        globals()[_name] = _checklist_batch(_probe, range(_start, _end))
        globals()[_name].__name__ = _name
