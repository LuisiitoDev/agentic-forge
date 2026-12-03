"""Translations of ApplyTransitionTests.cs:1-489, including theory rows."""

from datetime import timedelta

import pytest
from fakes.fake_github_reader import FakeGitHubReader
from fakes.recording_agent_dispatcher import RecordingAgentDispatcher
from fakes.recording_github_writer import RecordingGitHubWriter, WriteFailure

from agentic_forge.application.ports.agent_dispatch import AgentDispatch
from agentic_forge.application.ports.agent_run_outcome import AgentRunOutcome
from agentic_forge.application.ports.agent_run_status import AgentRunStatus
from agentic_forge.application.ports.agent_wait import AgentWait
from agentic_forge.application.ports.issue_comment import IssueComment
from agentic_forge.application.ports.pull_request_info import PullRequestInfo
from agentic_forge.application.ports.request_ref import RequestRef
from agentic_forge.application.requests.apply_context import ApplyContext
from agentic_forge.application.requests.apply_kind import ApplyKind
from agentic_forge.application.requests.apply_transition import ApplyTransition
from agentic_forge.domain.workflow.agent_run import AgentRun
from agentic_forge.domain.workflow.agent_status import AgentStatus
from agentic_forge.domain.workflow.reason import Reason
from agentic_forge.domain.workflow.result_thread import ResultThread
from agentic_forge.domain.workflow.retry_facts import RetryFacts
from agentic_forge.domain.workflow.stage import Stage
from agentic_forge.domain.workflow.stage_rules import after_run, launch, resume, retry, start_request
from agentic_forge.domain.workflow.state_effect import StateEffect
from agentic_forge.domain.workflow.state_label import StateLabel
from agentic_forge.domain.workflow.transition import Transition
from agentic_forge.domain.workflow.trusted_result import TrustedResult

BOT = "forge[bot]"
MARKER = "<!-- forge:orchestrator -->\n"
RUN_URL = "https://github.com/o/engine/actions/runs/5"
FIX = (
    "Fix the cause, then add the label `retry` to continue from the stage that stopped, "
    "or remove and add `forge` to start over."
)
REQUEST = RequestRef("o/r", 12)
WAIT = AgentWait(timedelta(seconds=20), 9, timedelta(seconds=5400))


class Rig:
    def __init__(self) -> None:
        self.log: list[str] = []
        self.reader = FakeGitHubReader()
        self.writer = RecordingGitHubWriter(self.reader, self.log)
        self.dispatcher = RecordingAgentDispatcher(self.log)
        self.apply = ApplyTransition(self.reader, self.writer, self.dispatcher, BOT)

    def execute(self, transition: Transition, context: ApplyContext | None = None):
        return self.apply.execute(REQUEST, transition, WAIT, context)


def blocked(reason: str, url: bool = True) -> str:
    return f"{MARKER}**Blocked.** {reason}\n\n{f'See the orchestrator run: {RUN_URL}\n\n' if url else ''}{FIX}"


def run_of(stage: Stage, status: str, plan_pr: bool = False) -> AgentRun:
    parsed = next((item for item in AgentStatus if item.name.lower().replace("_", "-") == status), AgentStatus.UNKNOWN)
    return AgentRun(
        "success", stage, TrustedResult(stage, "2026-12-01T09:30:00Z", parsed), "2026-12-01T09:00:00Z", plan_pr
    )


def test_start_ensures_labels_clears_state_then_dispatches_ba() -> None:
    rig = Rig()
    rig.reader.labels.add("forge")
    outcome = rig.execute(start_request(True, frozenset()))
    assert outcome.kind is ApplyKind.DISPATCHED
    assert rig.log == [
        f"ensure:{label}"
        for label in (
            "forge",
            "ready-for-dev",
            "clarified",
            "retry",
            "needs-clarification",
            "planning",
            "spec-review",
            "needs-review",
            "blocked",
        )
    ] + ["dispatch:ba"]
    assert rig.dispatcher.dispatches == [AgentDispatch("ba", REQUEST, 12)]
    assert outcome.run == rig.dispatcher.outcome


def test_clear_removes_only_present_state_labels() -> None:
    rig = Rig()
    rig.reader.labels.update(("forge", "blocked", "retry"))
    rig.execute(launch(Stage.BA, False, False))
    assert rig.log == ["remove:blocked", "dispatch:ba"] and "retry" in rig.reader.labels


def test_ba_complete_sets_planning_and_dispatches_planner_on_issue() -> None:
    rig = Rig()
    outcome = rig.execute(after_run(run_of(Stage.BA, "complete")))
    assert rig.log == ["add:planning", "dispatch:planner"]
    assert rig.dispatcher.dispatches == [AgentDispatch("planner", REQUEST, 12)]
    assert outcome.labels_added == ("planning",)


def test_set_removes_other_state_labels_before_adding_its_own() -> None:
    rig = Rig()
    rig.reader.labels.update(("needs-clarification", "blocked"))
    rig.execute(after_run(run_of(Stage.BA, "complete")))
    assert rig.log == ["remove:needs-clarification", "remove:blocked", "add:planning", "dispatch:planner"]


def test_planner_ready_removes_ready_for_dev_then_sets_spec_review() -> None:
    rig = Rig()
    rig.reader.labels.update(("ready-for-dev", "planning"))
    outcome = rig.execute(after_run(run_of(Stage.PLANNER, "ready-for-review", True)))
    assert rig.log == ["remove:ready-for-dev", "remove:planning", "add:spec-review"]
    assert outcome.kind is ApplyKind.HELD and not rig.dispatcher.dispatches and not outcome.comment_posted


def test_coder_ready_for_review_returns_review_pending() -> None:
    rig = Rig()
    outcome = rig.execute(after_run(run_of(Stage.CODER, "ready-for-review", True)))
    assert outcome.kind is ApplyKind.REVIEW_PENDING and rig.log == []


def test_retry_review_clears_state_and_returns_review_pending() -> None:
    rig = Rig()
    rig.reader.labels.add("blocked")
    outcome = rig.execute(launch(Stage.REVIEWER, True, True))
    assert outcome.kind is ApplyKind.REVIEW_PENDING and rig.log == ["remove:blocked"]


def test_reviewer_pass_sets_needs_review() -> None:
    rig = Rig()
    rig.reader.labels.add("spec-review")
    rig.execute(after_run(run_of(Stage.REVIEWER, "pass", True)))
    assert rig.log == ["remove:spec-review", "add:needs-review"]


def test_reviewer_changes_dispatches_planner_to_plan_pr() -> None:
    rig = Rig()
    rig.reader.plan_pull_request = PullRequestInfo(7, "abc")
    rig.reader.labels.add("ready-for-dev")
    rig.execute(after_run(run_of(Stage.REVIEWER, "changes-requested", True)))
    assert rig.log == ["remove:ready-for-dev", "add:planning", "dispatch:planner"]
    assert rig.dispatcher.dispatches == [AgentDispatch("planner", REQUEST, 7, 7, "forge/issue-12")]


def test_clarification_posts_exact_questions() -> None:
    rig = Rig()
    outcome = rig.execute(after_run(run_of(Stage.BA, "needs-clarification")))
    assert rig.log == ["add:needs-clarification", "comment"]
    assert rig.writer.bodies == [
        f"{MARKER}**Questions above.** Answer them in a comment, then add the label `clarified` to continue."
    ]
    assert outcome.comment_posted


def test_retry_from_question_posts_no_questions() -> None:
    rig = Rig()
    rig.reader.labels.add("blocked")
    facts = RetryFacts(
        frozenset({StateLabel.BLOCKED}),
        TrustedResult(Stage.BA, "2026-12-01T09:00:00Z", AgentStatus.NEEDS_CLARIFICATION),
        False,
        False,
    )
    rig.execute(retry(facts))
    assert rig.log == ["remove:blocked", "add:needs-clarification"]


def test_resume_ba_consumes_clarified_then_dispatches() -> None:
    rig = Rig()
    rig.reader.labels.add("needs-clarification")
    rig.execute(resume(True, None, None, False), ApplyContext(consumed_label="clarified"))
    assert rig.log == ["remove:needs-clarification", "dispatch:ba"]


def test_resume_planner_dispatches_on_plan_pr() -> None:
    rig = Rig()
    rig.reader.plan_pull_request = PullRequestInfo(7, "abc")
    rig.reader.labels.add("needs-clarification")
    planner = TrustedResult(Stage.PLANNER, "2026-12-01T09:05:00Z", AgentStatus.NEEDS_CLARIFICATION)
    rig.execute(resume(True, None, planner, True))
    assert rig.log == ["remove:needs-clarification", "add:planning", "dispatch:planner"]
    assert rig.dispatcher.dispatches[0].pull_request == 7


@pytest.mark.parametrize("label", ["retry", "clarified"])
def test_signal_label_removed_first_even_when_ignored(label: str) -> None:
    rig = Rig()
    rig.reader.labels.add(label)
    outcome = rig.execute(Transition.ignore(Reason.NOT_BLOCKED), ApplyContext(consumed_label=label))
    assert outcome.kind is ApplyKind.IGNORED and outcome.reason is Reason.NOT_BLOCKED and rig.log == [f"remove:{label}"]


def test_signal_precedes_other_writes() -> None:
    rig = Rig()
    rig.reader.labels.update(("blocked", "retry"))
    rig.execute(launch(Stage.BA, False, False), ApplyContext(consumed_label="retry"))
    assert rig.log == ["remove:retry", "remove:blocked", "dispatch:ba"]


def test_only_signal_label_can_be_consumed() -> None:
    rig = Rig()
    with pytest.raises(ValueError, match="Only the signal labels `clarified` and `retry` are consumed"):
        rig.execute(Transition.ignore(Reason.NOT_BLOCKED), ApplyContext(consumed_label="forge"))
    assert rig.log == []


def test_ignored_transition_writes_nothing_and_succeeds() -> None:
    rig = Rig()
    outcome = rig.execute(Transition.ignore(Reason.IN_PROGRESS))
    assert outcome.kind is ApplyKind.IGNORED and outcome.is_success and rig.log == []


TEXT_CASES = [
    (Reason.RUN_ENDED, "coder", "failure", None, "The `coder` run ended with `failure`."),
    (Reason.NO_RESULT, "planner", None, None, "The `planner` run produced no result comment."),
    (
        Reason.NO_PULL_REQUEST,
        "planner",
        None,
        None,
        "The planner reported a plan but no pull request exists for `forge/issue-12`.",
    ),
    (
        Reason.AGENT_BLOCKED,
        "coder",
        None,
        None,
        "The `coder` agent reported that it is blocked. Its result comment explains why.",
    ),
    (Reason.UNKNOWN_STATUS, "ba", None, "weird", "The `ba` agent reported an unknown status `weird`."),
    (
        Reason.NO_STAGE_TO_CONTINUE,
        "coder",
        None,
        "complete",
        "The latest result is `coder/complete`, so there is no stage to continue from.",
    ),
    (
        Reason.NO_STAGE_TO_CONTINUE,
        "coder",
        None,
        None,
        "The latest result is `coder/unknown`, so there is no stage to continue from.",
    ),
    (Reason.NO_PLAN_PULL_REQUEST_FOR_REVIEW, None, None, None, "There is no plan pull request to review."),
    (
        Reason.FILES_UNREADABLE,
        None,
        None,
        None,
        "Could not list the files the implementation changed, so it is not reviewed.",
    ),
    (
        Reason.PLAN_UNREADABLE,
        None,
        None,
        None,
        "Could not read the paths of the approved plan, so the implementation is not reviewed.",
    ),
]


@pytest.mark.parametrize("reason,agent,conclusion,status,text", TEXT_CASES)
def test_block_sets_blocked_and_posts_exact_orchestrator_text(reason, agent, conclusion, status, text) -> None:
    rig = Rig()
    rig.reader.labels.add("planning")
    outcome = rig.execute(
        Transition.block(reason), ApplyContext(agent=agent, conclusion=conclusion, status=status, run_url=RUN_URL)
    )
    assert rig.log == ["remove:planning", "add:blocked", "comment"]
    assert rig.writer.bodies == [blocked(text)]
    assert outcome.kind is ApplyKind.BLOCKED and outcome.reason is reason and not outcome.is_success


def test_review_block_lists_all_files() -> None:
    rig = Rig()
    rig.execute(Transition.block(Reason.OUT_OF_SCOPE), ApplyContext(files=["src/a.cs", "docs/b.md"], run_url=RUN_URL))
    assert rig.writer.bodies == [
        blocked(
            "The implementation changed files outside the paths the approved plan declares "
            "(`paths` of the Planner result):\n\n- `src/a.cs`\n- `docs/b.md`"
        )
    ]


def test_sensitive_block_lists_at_most_ten_files() -> None:
    rig = Rig()
    rig.execute(
        Transition.block(Reason.UNAPPROVED_SENSITIVE),
        ApplyContext(files=[f"src/auth/f{i}.cs" for i in range(1, 13)], run_url=RUN_URL),
    )
    body = rig.writer.bodies[0]
    assert "- `src/auth/f10.cs`" in body and "f11.cs" not in body


def test_untrusted_text_facts_are_filtered() -> None:
    rig = Rig()
    evil = "x`\n@everyone [click](http://evil)"
    rig.execute(
        Transition.block(Reason.OUT_OF_SCOPE),
        ApplyContext(
            agent=evil, conclusion=evil, status=evil, files=["ok/a.cs", evil, "bad`name"], run_url="http://evil/ x"
        ),
    )
    body = rig.writer.bodies[0]
    assert "evil" not in body and "@everyone" not in body and "bad`name" not in body
    assert "- `ok/a.cs`" in body and "See the orchestrator run" not in body


def test_run_not_started_blocks_request() -> None:
    rig = Rig()
    rig.dispatcher.outcome = AgentRunOutcome(AgentRunStatus.NOT_STARTED, "", None, None)
    outcome = rig.execute(after_run(run_of(Stage.BA, "complete")), ApplyContext(run_url=RUN_URL))
    assert rig.log == ["add:planning", "dispatch:planner", "remove:planning", "add:blocked", "comment"]
    assert rig.writer.bodies == [
        blocked(
            "The `planner` run did not start: no run titled `forge-planner-claude o/r#12` appeared after the dispatch."
        )
    ]
    assert (
        outcome.kind is ApplyKind.BLOCKED
        and outcome.run_failure is AgentRunStatus.NOT_STARTED
        and not outcome.is_success
    )


def test_run_timeout_blocks_request() -> None:
    rig = Rig()
    rig.dispatcher.outcome = AgentRunOutcome(AgentRunStatus.TIMED_OUT, "", None, 5)
    outcome = rig.execute(after_run(run_of(Stage.BA, "complete")), ApplyContext(run_url=RUN_URL))
    assert rig.writer.bodies == [blocked("The `planner` run did not finish within 5400 seconds.")]
    assert (
        outcome.run_failure is AgentRunStatus.TIMED_OUT
        and "blocked" in rig.reader.labels
        and "planning" not in rig.reader.labels
    )


def test_completed_failed_run_is_returned_for_next_decision() -> None:
    rig = Rig()
    rig.dispatcher.outcome = AgentRunOutcome(AgentRunStatus.COMPLETED, "failure", None, 5)
    outcome = rig.execute(after_run(run_of(Stage.BA, "complete")))
    assert (
        outcome.kind is ApplyKind.DISPATCHED
        and outcome.run is not None
        and outcome.run.conclusion == "failure"
        and outcome.run.run_id == 5
    )


def test_missing_plan_pr_blocks_before_dispatch() -> None:
    rig = Rig()
    rig.reader.labels.add("ready-for-dev")
    outcome = rig.execute(launch(Stage.CODER, True, True), ApplyContext(agent="coder", run_url=RUN_URL))
    assert outcome.kind is ApplyKind.BLOCKED and outcome.reason is Reason.NO_PULL_REQUEST
    assert not rig.dispatcher.dispatches and rig.log == ["add:blocked", "comment"]
    assert "No plan pull request exists for `forge/issue-12`." in rig.writer.bodies[0]


def test_repeated_block_does_not_relabel_or_recomment() -> None:
    rig = Rig()
    transition = Transition.block(Reason.NO_RESULT)
    context = ApplyContext(agent="coder", run_url=RUN_URL)
    rig.execute(transition, context)
    rig.log.clear()
    outcome = rig.execute(transition, context)
    assert (
        rig.log == []
        and not outcome.comment_posted
        and outcome.comment_already_present
        and outcome.kind is ApplyKind.BLOCKED
    )
    assert len(rig.writer.bodies) == 1


def test_repeated_clarification_posts_questions_once() -> None:
    rig = Rig()
    transition = after_run(run_of(Stage.BA, "needs-clarification"))
    rig.execute(transition)
    rig.log.clear()
    outcome = rig.execute(transition)
    assert rig.log == [] and outcome.comment_already_present and outcome.kind is ApplyKind.HELD


def test_new_round_after_another_comment_posts_questions_again() -> None:
    rig = Rig()
    transition = after_run(run_of(Stage.BA, "needs-clarification"))
    rig.execute(transition)
    rig.reader.comments[12].append(IssueComment("someone", "2026-12-01T11:00:00Z", "my answer"))
    rig.reader.labels.remove("needs-clarification")
    rig.execute(transition)
    assert len(rig.writer.bodies) == 2


def test_other_author_marker_is_not_engine_comment() -> None:
    rig = Rig()
    rig.reader.comments[12] = [
        IssueComment("impostor", "2026-12-01T10:00:00Z", blocked("The `coder` run produced no result comment.", False))
    ]
    outcome = rig.execute(Transition.block(Reason.NO_RESULT), ApplyContext(agent="coder"))
    assert outcome.comment_posted


def test_repeated_dispatch_is_skipped_from_labels() -> None:
    rig = Rig()
    transition = after_run(run_of(Stage.BA, "complete"))
    rig.execute(transition)
    rig.log.clear()
    outcome = rig.execute(transition)
    assert rig.log == [] and len(rig.dispatcher.dispatches) == 1
    assert outcome.kind is ApplyKind.ALREADY_DISPATCHED and outcome.is_success and outcome.run is None


def test_resume_whose_label_is_gone_is_not_dispatched_again() -> None:
    rig = Rig()
    transition = resume(True, None, None, False)
    rig.reader.labels.add("needs-clarification")
    rig.execute(transition)
    outcome = rig.execute(transition)
    assert len(rig.dispatcher.dispatches) == 1 and outcome.kind is ApplyKind.ALREADY_DISPATCHED


def test_label_write_failure_blocks_and_does_not_dispatch() -> None:
    rig = Rig()
    rig.writer.fail_on = "add:planning"
    with pytest.raises(WriteFailure):
        rig.execute(after_run(run_of(Stage.BA, "complete")))
    assert not rig.dispatcher.dispatches and "blocked" in rig.reader.labels and "planning" not in rig.reader.labels


def test_dispatch_failure_blocks_without_comment() -> None:
    rig = Rig()
    rig.dispatcher.throws = True
    with pytest.raises(WriteFailure):
        rig.execute(after_run(run_of(Stage.BA, "complete")))
    assert rig.reader.labels == {"blocked"} and rig.writer.bodies == []


def test_after_failed_dispatch_repeated_apply_sets_state_and_dispatches() -> None:
    rig = Rig()
    transition = after_run(run_of(Stage.BA, "complete"))
    rig.dispatcher.throws = True
    with pytest.raises(WriteFailure):
        rig.execute(transition)
    rig.dispatcher.throws = False
    outcome = rig.execute(transition)
    assert (
        outcome.kind is ApplyKind.DISPATCHED
        and len(rig.dispatcher.dispatches) == 1
        and rig.reader.labels == {"planning"}
    )


def test_comment_failure_throws_and_block_state_stays() -> None:
    rig = Rig()
    rig.writer.fail_on = "comment"
    with pytest.raises(WriteFailure):
        rig.execute(Transition.block(Reason.NO_RESULT), ApplyContext(agent="coder"))
    assert "blocked" in rig.reader.labels


def test_failure_to_mark_blocked_does_not_hide_first_failure() -> None:
    rig = Rig()
    rig.writer.fail_on = "add:"
    with pytest.raises(WriteFailure, match="add:planning"):
        rig.execute(after_run(run_of(Stage.BA, "complete")))


def test_label_reader_exception_propagates_unchanged_without_blocking() -> None:
    rig = Rig()
    error = LookupError("label read failed")

    class RaisingReader(FakeGitHubReader):
        def get_labels(self, request: RequestRef) -> set[str]:
            raise error

    apply = ApplyTransition(RaisingReader(), rig.writer, rig.dispatcher, BOT)
    with pytest.raises(LookupError) as caught:
        apply.execute(REQUEST, Transition.block(Reason.NO_RESULT), WAIT)
    assert caught.value is error and rig.log == []


def test_constructor_null_guards() -> None:
    rig = Rig()
    for values in (
        (None, rig.writer, rig.dispatcher, BOT),
        (rig.reader, None, rig.dispatcher, BOT),
        (rig.reader, rig.writer, None, BOT),
        (rig.reader, rig.writer, rig.dispatcher, None),
    ):
        with pytest.raises(TypeError):
            ApplyTransition(*values)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        rig.apply.execute(None, Transition.ignore(Reason.NONE), WAIT)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        rig.apply.execute(REQUEST, None, WAIT)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        rig.apply.execute(REQUEST, Transition.ignore(Reason.NONE), None)  # type: ignore[arg-type]


def test_plan_lookup_and_comment_reader_failures_are_blocked_then_rethrown() -> None:
    rig = Rig()
    error = LookupError("plan lookup failed")

    class RaisingPlanReader(FakeGitHubReader):
        def find_open_plan_pull_request(self, request: RequestRef):
            raise error

    reader = RaisingPlanReader()
    writer = RecordingGitHubWriter(reader, rig.log)
    apply = ApplyTransition(reader, writer, rig.dispatcher, BOT)
    with pytest.raises(LookupError) as caught:
        apply.execute(REQUEST, Transition.send(Stage.CODER, ResultThread.PLAN_PULL_REQUEST, StateEffect.keep()), WAIT)
    assert caught.value is error and reader.labels == {"blocked"} and not rig.dispatcher.dispatches

    class RaisingCommentsReader(FakeGitHubReader):
        def get_comments(self, repository: str, number: int):
            raise error

    reader2 = RaisingCommentsReader()
    writer2 = RecordingGitHubWriter(reader2, rig.log)
    with pytest.raises(LookupError) as caught2:
        ApplyTransition(reader2, writer2, rig.dispatcher, BOT).execute(
            REQUEST, Transition.block(Reason.NO_RESULT), WAIT
        )
    assert caught2.value is error and reader2.labels == {"blocked"}


def test_exception_inside_run_propagates_without_try_block() -> None:
    rig = Rig()
    error = LookupError("dispatch port failed")

    class RaisingDispatcher(RecordingAgentDispatcher):
        def dispatch_and_await(self, dispatch: AgentDispatch, wait: AgentWait) -> AgentRunOutcome:
            raise error

    with pytest.raises(LookupError) as caught:
        ApplyTransition(rig.reader, rig.writer, RaisingDispatcher(rig.log), BOT).execute(
            REQUEST, after_run(run_of(Stage.BA, "complete")), WAIT
        )
    assert caught.value is error and rig.reader.labels == {"blocked"}
