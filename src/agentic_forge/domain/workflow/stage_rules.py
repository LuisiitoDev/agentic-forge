"""Workflow transitions from Workflow/StageRules.cs:7-181."""

from collections.abc import Set as AbstractSet

from agentic_forge.domain.text import ordinal_key
from agentic_forge.domain.workflow.agent_run import AgentRun
from agentic_forge.domain.workflow.agent_status import AgentStatus
from agentic_forge.domain.workflow.outcome import Outcome
from agentic_forge.domain.workflow.reason import Reason
from agentic_forge.domain.workflow.result_thread import ResultThread
from agentic_forge.domain.workflow.retry_facts import RetryFacts
from agentic_forge.domain.workflow.run_rule import RunRule
from agentic_forge.domain.workflow.stage import Stage
from agentic_forge.domain.workflow.state_effect import StateEffect
from agentic_forge.domain.workflow.state_label import StateLabel
from agentic_forge.domain.workflow.state_labels import IN_PROGRESS_AT_START
from agentic_forge.domain.workflow.transition import Transition
from agentic_forge.domain.workflow.trusted_result import TrustedResult


def _ask_clarification(_: AgentRun) -> Transition:
    """Hold and post questions, as StageRules.cs:62-67 specifies."""
    return Transition(
        outcome=Outcome.HOLD,
        state=StateEffect.set_(StateLabel.NEEDS_CLARIFICATION),
        post_clarification_questions=True,
    )


def _send_planner_from_ba(_: AgentRun) -> Transition:
    return Transition.send(Stage.PLANNER, ResultThread.ISSUE, StateEffect.set_(StateLabel.PLANNING))


def _planner_result(run: AgentRun) -> Transition:
    return (
        Transition.hold(StateEffect.set_(StateLabel.SPEC_REVIEW), remove_ready_for_dev=True)
        if run.plan_pr_exists
        else Transition.block(Reason.NO_PULL_REQUEST)
    )


def _coder_ready(_: AgentRun) -> Transition:
    return Transition(outcome=Outcome.REVIEW, thread=ResultThread.PLAN_PULL_REQUEST)


def _reviewer_pass(_: AgentRun) -> Transition:
    return Transition.hold(StateEffect.set_(StateLabel.NEEDS_REVIEW))


def _reviewer_changes(_: AgentRun) -> Transition:
    return Transition.send(
        Stage.PLANNER,
        ResultThread.PLAN_PULL_REQUEST,
        StateEffect.set_(StateLabel.PLANNING),
        remove_ready_for_dev=True,
    )


def _agent_blocked(_: AgentRun) -> Transition:
    return Transition.block(Reason.AGENT_BLOCKED)


_RUN_RULES: tuple[RunRule, ...] = (
    RunRule(Stage.BA, AgentStatus.COMPLETE, _send_planner_from_ba),
    RunRule(Stage.PLANNER, AgentStatus.READY_FOR_REVIEW, _planner_result),
    RunRule(Stage.CODER, AgentStatus.READY_FOR_REVIEW, _coder_ready),
    RunRule(Stage.REVIEWER, AgentStatus.PASS, _reviewer_pass),
    RunRule(Stage.REVIEWER, AgentStatus.CHANGES_REQUESTED, _reviewer_changes),
    RunRule(Stage.BA, AgentStatus.NEEDS_CLARIFICATION, _ask_clarification),
    RunRule(Stage.PLANNER, AgentStatus.NEEDS_CLARIFICATION, _ask_clarification),
    RunRule(None, AgentStatus.BLOCKED, _agent_blocked),
)


def after_run(run: AgentRun) -> Transition:
    """Decide a completed run and freshness, as StageRules.cs:42-60 specifies."""
    if run.conclusion != "success":
        return Transition.block(Reason.RUN_ENDED)
    if run.latest is None or ordinal_key(run.latest.created_at) < ordinal_key(run.run_started_at):
        return Transition.block(Reason.NO_RESULT)
    for rule in _RUN_RULES:
        if rule.matches(run.stage, run.latest.status):
            return rule.decide(run)
    return Transition.block(Reason.UNKNOWN_STATUS)


def _next_stage(newest: TrustedResult) -> Stage | None:
    """Return the next stage in the retry table, as StageRules.cs:97-104 specifies."""
    return {
        (Stage.BA, AgentStatus.COMPLETE): Stage.PLANNER,
        (Stage.PLANNER, AgentStatus.READY_FOR_REVIEW): Stage.CODER,
        (Stage.CODER, AgentStatus.READY_FOR_REVIEW): Stage.REVIEWER,
        (Stage.REVIEWER, AgentStatus.CHANGES_REQUESTED): Stage.PLANNER,
    }.get((newest.stage, newest.status))


def _continue_from(newest: TrustedResult, facts: RetryFacts) -> Transition:
    next_stage = _next_stage(newest)
    if next_stage is not None:
        return launch(next_stage, facts.plan_pr_exists, facts.ready_for_dev_present)
    if newest.stage is Stage.REVIEWER and newest.status is AgentStatus.PASS:
        return Transition.hold(StateEffect.set_(StateLabel.NEEDS_REVIEW))
    if newest.status is AgentStatus.NEEDS_CLARIFICATION:
        return Transition.hold(StateEffect.set_(StateLabel.NEEDS_CLARIFICATION))
    return Transition.block(Reason.NO_STAGE_TO_CONTINUE)


def retry(facts: RetryFacts) -> Transition:
    """Continue only blocked requests, as StageRules.cs:69-95 specifies."""
    if StateLabel.BLOCKED not in facts.present_state_labels:
        return Transition.ignore(Reason.NOT_BLOCKED)
    newest = facts.newest
    if newest is None:
        return launch(Stage.BA, facts.plan_pr_exists, facts.ready_for_dev_present)
    if newest.status is AgentStatus.BLOCKED:
        return launch(newest.stage, facts.plan_pr_exists, facts.ready_for_dev_present)
    return _continue_from(newest, facts)


def launch(stage: Stage, plan_pr_exists: bool, ready_for_dev_present: bool) -> Transition:
    """Launch one stage again, as StageRules.cs:107-126 specifies."""
    if stage is Stage.BA:
        return Transition.send(Stage.BA, ResultThread.ISSUE, StateEffect.clear())
    if stage is Stage.PLANNER:
        thread = ResultThread.PLAN_PULL_REQUEST if plan_pr_exists else ResultThread.ISSUE
        return Transition.send(Stage.PLANNER, thread, StateEffect.set_(StateLabel.PLANNING), remove_ready_for_dev=True)
    if stage is Stage.CODER:
        if not plan_pr_exists or not ready_for_dev_present:
            return Transition.hold(StateEffect.set_(StateLabel.SPEC_REVIEW))
        return Transition.send(Stage.CODER, ResultThread.PLAN_PULL_REQUEST, StateEffect.clear())
    if not plan_pr_exists:
        return Transition.block(Reason.NO_PLAN_PULL_REQUEST_FOR_REVIEW)
    return Transition(outcome=Outcome.REVIEW, thread=ResultThread.PLAN_PULL_REQUEST, state=StateEffect.clear())


def start_request(forge_present: bool, present_state_labels: AbstractSet[StateLabel]) -> Transition:
    """Start only a request with forge and no in-progress state, per StageRules.cs:130-153."""
    if not forge_present:
        return Transition.ignore(Reason.FORGE_LABEL_GONE)
    if any(label in IN_PROGRESS_AT_START for label in present_state_labels):
        return Transition.ignore(Reason.IN_PROGRESS)
    return Transition(
        outcome=Outcome.DISPATCH,
        dispatch=Stage.BA,
        thread=ResultThread.ISSUE,
        state=StateEffect.clear(),
        ensure_labels=True,
    )


def resume(
    needs_clarification_present: bool,
    ba: TrustedResult | None,
    planner: TrustedResult | None,
    plan_pr_exists: bool,
) -> Transition:
    """Resume the newest relevant clarification stage, per StageRules.cs:155-181."""
    if not needs_clarification_present:
        return Transition.ignore(Reason.NOT_WAITING_FOR_CLARIFICATION)
    resume_planner = planner is not None and (
        ba is None or ordinal_key(planner.created_at) > ordinal_key(ba.created_at)
    )
    if resume_planner:
        thread = ResultThread.PLAN_PULL_REQUEST if plan_pr_exists else ResultThread.ISSUE
        return Transition.send(Stage.PLANNER, thread, StateEffect.set_(StateLabel.PLANNING))
    return Transition.send(Stage.BA, ResultThread.ISSUE, StateEffect.remove(StateLabel.NEEDS_CLARIFICATION))
