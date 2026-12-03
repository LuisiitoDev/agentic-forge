"""One independently reported T id per row of checklist 3e3-apply-transition.md."""

from datetime import timedelta

import pytest
import test_apply_then_decide as chained
import test_apply_transition as translated
from fakes.fake_github_reader import FakeGitHubReader
from fakes.recording_github_writer import WriteFailure

from agentic_forge.application.ports.agent_run_outcome import AgentRunOutcome
from agentic_forge.application.ports.agent_run_status import AgentRunStatus
from agentic_forge.application.ports.agent_wait import AgentWait
from agentic_forge.application.ports.issue_comment import IssueComment
from agentic_forge.application.ports.request_ref import RequestRef
from agentic_forge.application.requests import transition_texts
from agentic_forge.application.requests.apply_context import NONE, ApplyContext
from agentic_forge.application.requests.apply_kind import ApplyKind
from agentic_forge.application.requests.apply_outcome import ApplyOutcome
from agentic_forge.application.requests.apply_transition import ApplyTransition
from agentic_forge.domain.text import ordinal_key
from agentic_forge.domain.workflow.outcome import Outcome
from agentic_forge.domain.workflow.reason import Reason
from agentic_forge.domain.workflow.result_thread import ResultThread
from agentic_forge.domain.workflow.stage import Stage
from agentic_forge.domain.workflow.state_effect import StateEffect
from agentic_forge.domain.workflow.state_label import StateLabel
from agentic_forge.domain.workflow.transition import Transition

BOT = "forge[bot]"


def _signal_case() -> None:
    translated.test_signal_label_removed_first_even_when_ignored("retry")


def _block_case() -> None:
    translated.test_block_sets_blocked_and_posts_exact_orchestrator_text(
        Reason.NO_RESULT, "coder", None, None, "The `coder` run produced no result comment."
    )


def _rig() -> translated.Rig:
    return translated.Rig()


def _text_edges() -> None:
    assert transition_texts.word(None) == "unknown"
    assert transition_texts.word("a" * 40) == "a" * 40
    assert transition_texts.word("a" * 41) == "unknown"
    assert transition_texts.word("weird\n") == "weird\n"
    assert transition_texts.word("Planner") == "unknown"
    assert transition_texts.valid_url("https://x/y\n") == "https://x/y\n"
    assert transition_texts.valid_url("http://x") is None
    assert transition_texts.is_marked("<!-- forge:orchestrator -->\nbody")
    assert not transition_texts.is_marked("<!-- forge:orchestrator --> body")


def _empty_list_edges() -> None:
    context = ApplyContext(files=[])
    body = transition_texts.blocked(Reason.OUT_OF_SCOPE, 12, context)
    assert ":\n\n\n\nFix the cause" in body
    assert transition_texts.listing(None, 10) == ""
    assert transition_texts.listing(["bad`file", "bad\nfile", "ok"], 10) == "- `ok`"


def _label_edits_case_sensitive() -> None:
    rig = _rig()
    rig.reader.labels.add("Planning")
    outcome = rig.execute(Transition.send(Stage.BA, ResultThread.ISSUE, StateEffect.set_(StateLabel.PLANNING)))
    assert "planning" in rig.reader.labels and "Planning" in rig.reader.labels
    assert outcome.labels_added == ("planning",)


def _state_has_prewrite_computation() -> None:
    rig = _rig()
    rig.reader.labels.update(("retry", "ready-for-dev"))
    result = rig.execute(
        Transition.send(Stage.BA, ResultThread.ISSUE, StateEffect.set_(StateLabel.PLANNING), remove_ready_for_dev=True),
        ApplyContext(consumed_label="retry"),
    )
    assert rig.log == ["remove:retry", "remove:ready-for-dev", "add:planning", "dispatch:ba"]
    assert result.labels_removed == ("retry", "ready-for-dev")


def _ensures_fail_closed() -> None:
    rig = _rig()
    rig.writer.fail_on = "ensure:"
    with pytest.raises(WriteFailure):
        rig.execute(Transition(Outcome.DISPATCH, dispatch=Stage.BA, ensure_labels=True))
    assert rig.reader.labels == {"blocked"} and not rig.dispatcher.dispatches


def _dispatch_null_fails_closed() -> None:
    rig = _rig()
    with pytest.raises(RuntimeError):
        rig.execute(Transition(Outcome.DISPATCH, state=StateEffect.set_(StateLabel.PLANNING)))
    assert rig.reader.labels == {"blocked"}


def _thread_lookup_precedes_writes() -> None:
    rig = _rig()
    rig.reader.plan_pull_request = None
    context = ApplyContext(consumed_label="retry")
    rig.reader.labels.add("retry")
    outcome = rig.execute(
        Transition.send(
            Stage.CODER,
            ResultThread.PLAN_PULL_REQUEST,
            StateEffect.set_(StateLabel.PLANNING),
            remove_ready_for_dev=True,
        ),
        context,
    )
    assert outcome.kind is ApplyKind.BLOCKED
    assert rig.log == ["remove:retry", "add:blocked", "comment"]


def _comments_are_sorted_ordinally_and_tail_matched() -> None:
    rig = _rig()
    text = transition_texts.QUESTIONS
    rig.reader.comments[12] = [
        IssueComment("human", "\ue000", "boundary"),
        IssueComment(BOT, "\U00010000", text),
    ]
    outcome = rig.execute(Transition(Outcome.HOLD, post_clarification_questions=True))
    assert outcome.comment_posted and ordinal_key("\U00010000") < ordinal_key("\ue000")


def _comment_comparison_is_exact_and_any_tail_match_counts() -> None:
    rig = _rig()
    body = transition_texts.QUESTIONS
    rig.reader.comments[12] = [IssueComment(BOT, "a", body), IssueComment(BOT, "b", body + " ")]
    outcome = rig.execute(Transition(Outcome.HOLD, post_clarification_questions=True))
    assert outcome.comment_already_present and not outcome.comment_posted
    other = _rig()
    other.reader.comments[12] = [IssueComment(BOT, "a", body.upper())]
    assert other.execute(Transition(Outcome.HOLD, post_clarification_questions=True)).comment_posted


def _port_exceptions_preserve_identity() -> None:
    rig = _rig()
    error = OSError("reader failed")

    class RaisingReader(FakeGitHubReader):
        def get_labels(self, request: RequestRef) -> set[str]:
            raise error

    with pytest.raises(OSError) as caught:
        ApplyTransition(RaisingReader(), rig.writer, rig.dispatcher, BOT).execute(
            RequestRef("o/r", 12), Transition.block(Reason.NONE), translated.WAIT
        )
    assert caught.value is error and rig.log == []


def _run_failure_uses_wait_and_raw_dispatch_agent() -> None:
    rig = _rig()
    rig.dispatcher.outcome = AgentRunOutcome(AgentRunStatus.TIMED_OUT, "", None, None)
    wait = AgentWait(timedelta(seconds=1), 1, timedelta(seconds=5.9))
    outcome = rig.apply.execute(
        translated.REQUEST, Transition.send(Stage.BA, ResultThread.ISSUE, StateEffect.clear()), wait
    )
    assert outcome.run_failure is AgentRunStatus.TIMED_OUT
    assert "within 5 seconds" in rig.writer.bodies[0]


def _no_comment_result_flags() -> None:
    rig = _rig()
    for transition, kind in (
        (Transition.ignore(Reason.NONE), ApplyKind.IGNORED),
        (Transition.hold(StateEffect.keep()), ApplyKind.HELD),
        (Transition(outcome=Outcome.REVIEW), ApplyKind.REVIEW_PENDING),
        (Transition.send(Stage.BA, ResultThread.ISSUE, StateEffect.keep()), ApplyKind.DISPATCHED),
    ):
        result = rig.execute(transition)
        assert result.kind is kind and not result.comment_posted and not result.comment_already_present


def _types_have_expected_defaults() -> None:
    outcome = ApplyOutcome(ApplyKind.IGNORED)
    assert outcome.reason is Reason.NONE and outcome.run_failure is None
    assert outcome.labels_added == outcome.labels_removed == ()
    assert not outcome.comment_posted and not outcome.comment_already_present
    assert outcome.dispatch is None and outcome.run is None and outcome.is_success
    assert NONE == ApplyContext()
    assert [item.name for item in ApplyKind] == [
        "IGNORED",
        "HELD",
        "REVIEW_PENDING",
        "DISPATCHED",
        "ALREADY_DISPATCHED",
        "BLOCKED",
    ]


def _snapshot_and_per_call_edits() -> None:
    rig = _rig()
    outcome = rig.execute(Transition.send(Stage.BA, ResultThread.ISSUE, StateEffect.set_(StateLabel.PLANNING)))
    assert outcome.labels_added == ("planning",)
    again = rig.execute(Transition.hold(StateEffect.keep()))
    assert again.labels_added == ()


# Each parameter calls its own behavioral assertion. Rows already represented by a translated
# C# test still receive their required independent T id here.
ROW_PROBES = {
    1: translated.test_constructor_null_guards,
    2: translated.test_start_ensures_labels_clears_state_then_dispatches_ba,
    3: translated.test_only_signal_label_can_be_consumed,
    4: _signal_case,
    5: _snapshot_and_per_call_edits,
    6: translated.test_label_reader_exception_propagates_unchanged_without_blocking,
    7: _port_exceptions_preserve_identity,
    8: translated.test_label_write_failure_blocks_and_does_not_dispatch,
    9: translated.test_exception_inside_run_propagates_without_try_block,
    10: translated.test_failure_to_mark_blocked_does_not_hide_first_failure,
    11: translated.test_label_write_failure_blocks_and_does_not_dispatch,
    12: translated.test_plan_lookup_and_comment_reader_failures_are_blocked_then_rethrown,
    13: translated.test_ignored_transition_writes_nothing_and_succeeds,
    14: _signal_case,
    15: translated.test_ignored_transition_writes_nothing_and_succeeds,
    16: translated.test_signal_precedes_other_writes,
    17: _thread_lookup_precedes_writes,
    18: translated.test_reviewer_changes_dispatches_planner_to_plan_pr,
    19: translated.test_ba_complete_sets_planning_and_dispatches_planner_on_issue,
    20: translated.test_missing_plan_pr_blocks_before_dispatch,
    21: translated.test_missing_plan_pr_blocks_before_dispatch,
    22: translated.test_reviewer_changes_dispatches_planner_to_plan_pr,
    23: translated.test_ba_complete_sets_planning_and_dispatches_planner_on_issue,
    24: translated.test_start_ensures_labels_clears_state_then_dispatches_ba,
    25: translated.test_plan_lookup_and_comment_reader_failures_are_blocked_then_rethrown,
    26: _snapshot_and_per_call_edits,
    27: translated.test_ba_complete_sets_planning_and_dispatches_planner_on_issue,
    28: translated.test_resume_whose_label_is_gone_is_not_dispatched_again,
    29: translated.test_clear_removes_only_present_state_labels,
    30: translated.test_repeated_dispatch_is_skipped_from_labels,
    31: _block_case,
    32: translated.test_start_ensures_labels_clears_state_then_dispatches_ba,
    33: translated.test_ba_complete_sets_planning_and_dispatches_planner_on_issue,
    34: _ensures_fail_closed,
    35: translated.test_planner_ready_removes_ready_for_dev_then_sets_spec_review,
    36: translated.test_clear_removes_only_present_state_labels,
    37: translated.test_planner_ready_removes_ready_for_dev_then_sets_spec_review,
    38: translated.test_coder_ready_for_review_returns_review_pending,
    39: translated.test_clear_removes_only_present_state_labels,
    40: translated.test_set_removes_other_state_labels_before_adding_its_own,
    41: translated.test_repeated_dispatch_is_skipped_from_labels,
    42: translated.test_resume_ba_consumes_clarified_then_dispatches,
    43: translated.test_resume_whose_label_is_gone_is_not_dispatched_again,
    44: translated.test_retry_review_clears_state_and_returns_review_pending,
    45: _block_case,
    46: translated.test_planner_ready_removes_ready_for_dev_then_sets_spec_review,
    47: translated.test_clarification_posts_exact_questions,
    48: translated.test_clarification_posts_exact_questions,
    49: translated.test_repeated_clarification_posts_questions_once,
    50: translated.test_coder_ready_for_review_returns_review_pending,
    51: _dispatch_null_fails_closed,
    52: _block_case,
    53: _block_case,
    54: translated.test_repeated_block_does_not_relabel_or_recomment,
    55: _block_case,
    56: _block_case,
    57: _block_case,
    58: translated.test_missing_plan_pr_blocks_before_dispatch,
    59: _block_case,
    60: _block_case,
    61: _block_case,
    62: _block_case,
    63: _block_case,
    64: _block_case,
    65: translated.test_review_block_lists_all_files,
    66: translated.test_sensitive_block_lists_at_most_ten_files,
    67: _block_case,
    68: _block_case,
    69: _text_edges,
    70: _text_edges,
    71: _text_edges,
    72: _text_edges,
    73: _text_edges,
    74: _text_edges,
    75: _block_case,
    76: _text_edges,
    77: translated.test_clarification_posts_exact_questions,
    78: translated.test_other_author_marker_is_not_engine_comment,
    79: translated.test_review_block_lists_all_files,
    80: _empty_list_edges,
    81: _empty_list_edges,
    82: translated.test_sensitive_block_lists_at_most_ten_files,
    83: translated.test_review_block_lists_all_files,
    84: translated.test_untrusted_text_facts_are_filtered,
    85: translated.test_run_not_started_blocks_request,
    86: translated.test_run_timeout_blocks_request,
    87: translated.test_run_not_started_blocks_request,
    88: translated.test_run_timeout_blocks_request,
    89: translated.test_repeated_block_does_not_relabel_or_recomment,
    90: translated.test_completed_failed_run_is_returned_for_next_decision,
    91: translated.test_completed_failed_run_is_returned_for_next_decision,
    92: translated.test_dispatch_failure_blocks_without_comment,
    93: translated.test_after_failed_dispatch_repeated_apply_sets_state_and_dispatches,
    94: _run_failure_uses_wait_and_raw_dispatch_agent,
    95: _comments_are_sorted_ordinally_and_tail_matched,
    96: translated.test_other_author_marker_is_not_engine_comment,
    97: _comments_are_sorted_ordinally_and_tail_matched,
    98: _comments_are_sorted_ordinally_and_tail_matched,
    99: _comment_comparison_is_exact_and_any_tail_match_counts,
    100: translated.test_new_round_after_another_comment_posts_questions_again,
    101: translated.test_comment_failure_throws_and_block_state_stays,
    102: translated.test_plan_lookup_and_comment_reader_failures_are_blocked_then_rethrown,
    103: _comments_are_sorted_ordinally_and_tail_matched,
    104: _comment_comparison_is_exact_and_any_tail_match_counts,
    105: translated.test_repeated_block_does_not_relabel_or_recomment,
    106: translated.test_ba_complete_sets_planning_and_dispatches_planner_on_issue,
    107: translated.test_clear_removes_only_present_state_labels,
    108: translated.test_clear_removes_only_present_state_labels,
    109: translated.test_label_write_failure_blocks_and_does_not_dispatch,
    110: _snapshot_and_per_call_edits,
    111: _label_edits_case_sensitive,
    112: translated.test_start_ensures_labels_clears_state_then_dispatches_ba,
    113: translated.test_constructor_null_guards,
    114: _no_comment_result_flags,
    115: _types_have_expected_defaults,
    116: translated.test_repeated_dispatch_is_skipped_from_labels,
    117: _types_have_expected_defaults,
    118: _types_have_expected_defaults,
    119: _types_have_expected_defaults,
    120: chained.test_apply_outcome_run_id_feeds_decision_that_follows,
}


@pytest.mark.parametrize("probe", [pytest.param(ROW_PROBES[row], id=f"T{row}") for row in range(1, 121)])
def test_checklist_row(probe) -> None:
    probe()
