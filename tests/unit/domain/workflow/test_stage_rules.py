"""Translated WorkflowRulesTests cases and W1-W76 checklist characterisation."""

from typing import cast

import pytest

from agentic_forge.domain.approval.writer_facts import WriterFacts
from agentic_forge.domain.workflow.agent_run import AgentRun
from agentic_forge.domain.workflow.agent_status import AgentStatus
from agentic_forge.domain.workflow.human_event_gate import evaluate
from agentic_forge.domain.workflow.human_route import HumanRoute
from agentic_forge.domain.workflow.outcome import Outcome
from agentic_forge.domain.workflow.reason import Reason
from agentic_forge.domain.workflow.result_thread import ResultThread
from agentic_forge.domain.workflow.retry_facts import RetryFacts
from agentic_forge.domain.workflow.stage import Stage
from agentic_forge.domain.workflow.stage_rules import after_run, launch, resume, retry, start_request
from agentic_forge.domain.workflow.state_effect import StateEffect
from agentic_forge.domain.workflow.state_effect_kind import StateEffectKind
from agentic_forge.domain.workflow.state_label import StateLabel
from agentic_forge.domain.workflow.state_labels import IN_PROGRESS_AT_START, after, name
from agentic_forge.domain.workflow.transition import Transition
from agentic_forge.domain.workflow.trusted_result import TrustedResult

FRESH = "2026-12-01T10:00:00Z"
WRITER = WriterFacts("bob", "User", "write")


def result(stage: Stage, status: AgentStatus, created_at: str = FRESH) -> TrustedResult:
    return TrustedResult(stage, created_at, status)


def run(
    stage: Stage,
    status: AgentStatus,
    *,
    conclusion: str = "success",
    created_at: str = FRESH,
    started: str = "2026-12-01T09:00:00Z",
    plan_pr: bool = True,
) -> AgentRun:
    return AgentRun(conclusion, stage, result(stage, status, created_at), started, plan_pr)


def blocked(reason: Reason) -> Transition:
    return Transition.block(reason)


def _check(number: int) -> None:
    if number == 1:
        from agentic_forge.domain.workflow.agent_statuses import parse

        for raw, expected in (
            ("complete", AgentStatus.COMPLETE),
            ("ready-for-review", AgentStatus.READY_FOR_REVIEW),
            ("pass", AgentStatus.PASS),
            ("changes-requested", AgentStatus.CHANGES_REQUESTED),
            ("needs-clarification", AgentStatus.NEEDS_CLARIFICATION),
            ("blocked", AgentStatus.BLOCKED),
        ):
            assert parse(raw) is expected
    elif number == 2:
        from agentic_forge.domain.workflow.agent_statuses import parse

        for raw in ("Complete", "blocked ", None):
            assert parse(raw) is AgentStatus.UNKNOWN
    elif number == 3:
        from agentic_forge.domain.workflow.result_comment import ResultComment
        from agentic_forge.domain.workflow.result_trust import trusted

        assert (
            trusted(
                [
                    ResultComment(None, FRESH, "## BA result:", "complete"),
                    ResultComment("Forge[bot]", FRESH, "## BA result:", "complete"),
                ],
                "forge[bot]",
            )
            == []
        )
    elif number == 4:
        from agentic_forge.domain.workflow.result_trust import stage_of

        assert stage_of("## BA result: complete") is Stage.BA
        assert stage_of("## Result: complete") is None and stage_of(None) is None
    elif number in (5, 6, 7):
        from agentic_forge.domain.workflow.result_comment import ResultComment
        from agentic_forge.domain.workflow.result_trust import latest, trusted

        comments = [
            ResultComment("bot", "2026-12-01T09:30:00Z", "## BA result:", "complete"),
            ResultComment("bot", "2026-12-01T10:00:00Z", "## Planner result:", "complete"),
        ]
        if number == 5:
            tied = [
                ResultComment("bot", FRESH, "## BA result:", "blocked"),
                ResultComment("bot", FRESH, "## BA result:", "complete"),
            ]
            assert trusted(tied, "bot")[-1].status is AgentStatus.COMPLETE
        elif number == 6:
            assert latest(comments, "bot") == result(Stage.PLANNER, AgentStatus.COMPLETE)
        else:
            assert latest(comments[:1], "bot", Stage.PLANNER) is None
    elif number == 8:
        assert after_run(run(Stage.BA, AgentStatus.COMPLETE, conclusion="failure")) == blocked(Reason.RUN_ENDED)
        assert after_run(run(Stage.BA, AgentStatus.COMPLETE, conclusion="cancelled")) == blocked(Reason.RUN_ENDED)
    elif number == 9:
        assert after_run(AgentRun("success", Stage.BA, None, FRESH, True)) == blocked(Reason.NO_RESULT)
    elif number == 10:
        assert after_run(run(Stage.BA, AgentStatus.COMPLETE, created_at="2026-12-01T08:00:00Z")) == blocked(
            Reason.NO_RESULT
        )
    elif number == 11:
        assert after_run(run(Stage.BA, AgentStatus.COMPLETE, created_at=FRESH, started=FRESH)).dispatch is Stage.PLANNER
    elif number == 12:
        assert after_run(run(Stage.BA, AgentStatus.COMPLETE, started="")).dispatch is Stage.PLANNER
    elif number == 13:
        assert after_run(run(Stage.BA, AgentStatus.COMPLETE)) == Transition.send(
            Stage.PLANNER, ResultThread.ISSUE, StateEffect.set_(StateLabel.PLANNING)
        )
    elif number == 14:
        assert after_run(run(Stage.PLANNER, AgentStatus.READY_FOR_REVIEW, plan_pr=True)) == Transition.hold(
            StateEffect.set_(StateLabel.SPEC_REVIEW), True
        )
    elif number == 15:
        assert after_run(run(Stage.PLANNER, AgentStatus.READY_FOR_REVIEW, plan_pr=False)) == blocked(
            Reason.NO_PULL_REQUEST
        )
    elif number == 16:
        assert after_run(run(Stage.CODER, AgentStatus.READY_FOR_REVIEW, plan_pr=False)) == Transition(
            Outcome.REVIEW, thread=ResultThread.PLAN_PULL_REQUEST
        )
    elif number == 17:
        assert after_run(run(Stage.REVIEWER, AgentStatus.PASS)) == Transition.hold(
            StateEffect.set_(StateLabel.NEEDS_REVIEW)
        )
    elif number == 18:
        assert after_run(run(Stage.REVIEWER, AgentStatus.CHANGES_REQUESTED)) == Transition.send(
            Stage.PLANNER, ResultThread.PLAN_PULL_REQUEST, StateEffect.set_(StateLabel.PLANNING), True
        )
    elif number in (19, 20):
        stage = Stage.BA if number == 19 else Stage.PLANNER
        tr = after_run(run(stage, AgentStatus.NEEDS_CLARIFICATION))
        assert tr == Transition(
            Outcome.HOLD, state=StateEffect.set_(StateLabel.NEEDS_CLARIFICATION), post_clarification_questions=True
        )
    elif number == 21:
        assert after_run(run(Stage.CODER, AgentStatus.BLOCKED)) == blocked(Reason.AGENT_BLOCKED)
    elif number == 22:
        for stage, status in (
            (Stage.CODER, AgentStatus.NEEDS_CLARIFICATION),
            (Stage.REVIEWER, AgentStatus.COMPLETE),
            (Stage.BA, AgentStatus.UNKNOWN),
        ):
            assert after_run(run(stage, status)) == blocked(Reason.UNKNOWN_STATUS)
    elif number == 23:
        facts = RetryFacts(frozenset({StateLabel.NEEDS_REVIEW}), result(Stage.BA, AgentStatus.COMPLETE), True, True)
        assert retry(facts) == Transition.ignore(Reason.NOT_BLOCKED)
    elif number in range(24, 35):
        scenarios = {
            24: (None, True, True, Transition.send(Stage.BA, ResultThread.ISSUE, StateEffect.clear())),
            25: (
                result(Stage.BA, AgentStatus.BLOCKED),
                True,
                True,
                Transition.send(Stage.BA, ResultThread.ISSUE, StateEffect.clear()),
            ),
            26: (
                result(Stage.BA, AgentStatus.COMPLETE),
                False,
                True,
                Transition.send(Stage.PLANNER, ResultThread.ISSUE, StateEffect.set_(StateLabel.PLANNING), True),
            ),
            27: (
                result(Stage.PLANNER, AgentStatus.READY_FOR_REVIEW),
                True,
                True,
                Transition.send(Stage.CODER, ResultThread.PLAN_PULL_REQUEST, StateEffect.clear()),
            ),
            28: (
                result(Stage.PLANNER, AgentStatus.READY_FOR_REVIEW),
                True,
                False,
                Transition.hold(StateEffect.set_(StateLabel.SPEC_REVIEW)),
            ),
            29: (
                result(Stage.CODER, AgentStatus.READY_FOR_REVIEW),
                True,
                True,
                Transition(Outcome.REVIEW, thread=ResultThread.PLAN_PULL_REQUEST, state=StateEffect.clear()),
            ),
            30: (
                result(Stage.CODER, AgentStatus.READY_FOR_REVIEW),
                False,
                True,
                blocked(Reason.NO_PLAN_PULL_REQUEST_FOR_REVIEW),
            ),
            31: (
                result(Stage.REVIEWER, AgentStatus.CHANGES_REQUESTED),
                True,
                True,
                Transition.send(
                    Stage.PLANNER, ResultThread.PLAN_PULL_REQUEST, StateEffect.set_(StateLabel.PLANNING), True
                ),
            ),
            32: (
                result(Stage.REVIEWER, AgentStatus.PASS),
                True,
                True,
                Transition.hold(StateEffect.set_(StateLabel.NEEDS_REVIEW)),
            ),
            33: (
                result(Stage.CODER, AgentStatus.NEEDS_CLARIFICATION),
                True,
                True,
                Transition.hold(StateEffect.set_(StateLabel.NEEDS_CLARIFICATION)),
            ),
            34: (result(Stage.CODER, AgentStatus.COMPLETE), True, True, blocked(Reason.NO_STAGE_TO_CONTINUE)),
        }
        newest, pr, ready, expected = scenarios[number]
        assert retry(RetryFacts(frozenset({StateLabel.BLOCKED}), newest, pr, ready)) == expected
    elif number in range(35, 43):
        scenarios = {
            35: (Stage.BA, True, True, Transition.send(Stage.BA, ResultThread.ISSUE, StateEffect.clear())),
            36: (
                Stage.PLANNER,
                False,
                False,
                Transition.send(Stage.PLANNER, ResultThread.ISSUE, StateEffect.set_(StateLabel.PLANNING), True),
            ),
            37: (
                Stage.PLANNER,
                True,
                True,
                Transition.send(
                    Stage.PLANNER, ResultThread.PLAN_PULL_REQUEST, StateEffect.set_(StateLabel.PLANNING), True
                ),
            ),
            38: (Stage.CODER, False, True, Transition.hold(StateEffect.set_(StateLabel.SPEC_REVIEW))),
            39: (Stage.CODER, True, False, Transition.hold(StateEffect.set_(StateLabel.SPEC_REVIEW))),
            40: (
                Stage.CODER,
                True,
                True,
                Transition.send(Stage.CODER, ResultThread.PLAN_PULL_REQUEST, StateEffect.clear()),
            ),
            41: (Stage.REVIEWER, False, True, blocked(Reason.NO_PLAN_PULL_REQUEST_FOR_REVIEW)),
            42: (
                Stage.REVIEWER,
                True,
                True,
                Transition(Outcome.REVIEW, thread=ResultThread.PLAN_PULL_REQUEST, state=StateEffect.clear()),
            ),
        }
        stage, pr, ready, expected = scenarios[number]
        assert launch(stage, pr, ready) == expected
    elif number in range(43, 50):
        labels = {
            43: frozenset(),
            44: frozenset({StateLabel.NEEDS_CLARIFICATION}),
            45: frozenset({StateLabel.PLANNING}),
            46: frozenset({StateLabel.SPEC_REVIEW}),
            47: frozenset({StateLabel.NEEDS_REVIEW}),
            48: frozenset({StateLabel.BLOCKED}),
            49: frozenset(),
        }[number]
        expected = (
            Transition.ignore(Reason.FORGE_LABEL_GONE)
            if number == 43
            else (
                Transition.ignore(Reason.IN_PROGRESS)
                if number in (44, 45, 46, 47)
                else Transition(Outcome.DISPATCH, dispatch=Stage.BA, state=StateEffect.clear(), ensure_labels=True)
            )
        )
        assert start_request(number != 43, labels) == expected
    elif number in range(50, 57):
        ba = result(Stage.BA, AgentStatus.COMPLETE, "2026-12-01T09:00:00Z")
        planner = result(Stage.PLANNER, AgentStatus.COMPLETE, "2026-12-01T10:00:00Z")
        cases = {
            50: (False, None, None, True, Transition.ignore(Reason.NOT_WAITING_FOR_CLARIFICATION)),
            51: (
                True,
                ba,
                planner,
                True,
                Transition.send(Stage.PLANNER, ResultThread.PLAN_PULL_REQUEST, StateEffect.set_(StateLabel.PLANNING)),
            ),
            52: (
                True,
                None,
                result(Stage.PLANNER, AgentStatus.COMPLETE),
                False,
                Transition.send(Stage.PLANNER, ResultThread.ISSUE, StateEffect.set_(StateLabel.PLANNING)),
            ),
            53: (
                True,
                ba,
                planner,
                False,
                Transition.send(Stage.PLANNER, ResultThread.ISSUE, StateEffect.set_(StateLabel.PLANNING)),
            ),
            54: (
                True,
                result(Stage.BA, AgentStatus.COMPLETE, FRESH),
                result(Stage.PLANNER, AgentStatus.COMPLETE, FRESH),
                True,
                Transition.send(Stage.BA, ResultThread.ISSUE, StateEffect.remove(StateLabel.NEEDS_CLARIFICATION)),
            ),
            55: (
                True,
                result(Stage.BA, AgentStatus.COMPLETE, FRESH),
                result(Stage.PLANNER, AgentStatus.COMPLETE, "2026-12-01T09:00:00Z"),
                True,
                Transition.send(Stage.BA, ResultThread.ISSUE, StateEffect.remove(StateLabel.NEEDS_CLARIFICATION)),
            ),
            56: (
                True,
                result(Stage.BA, AgentStatus.NEEDS_CLARIFICATION),
                None,
                True,
                Transition.send(Stage.BA, ResultThread.ISSUE, StateEffect.remove(StateLabel.NEEDS_CLARIFICATION)),
            ),
        }
        waiting, ba_result, planner_result, pr, expected = cases[number]
        assert resume(waiting, ba_result, planner_result, pr) == expected
    elif number in range(57, 64):
        cases = {
            57: ("issues/edited", "forge", True, HumanRoute.IGNORED, Reason.NOT_A_HUMAN_EVENT, None),
            58: ("issues/labeled", "forge", False, HumanRoute.IGNORED, Reason.LABEL_NOT_CONFIRMED, None),
            59: ("issues/labeled", "forge", True, HumanRoute.IGNORED, Reason.SENDER_NOT_AUTHORISED, None),
            60: ("issues/labeled", "forge", True, HumanRoute.START_REQUEST, Reason.NONE, None),
            61: ("issues/labeled", "ready-for-dev", True, HumanRoute.APPROVE, Reason.NONE, None),
            62: ("issues/labeled", "clarified", True, HumanRoute.RESUME, Reason.NONE, "clarified"),
            63: ("issues/labeled", "retry", True, HumanRoute.RETRY, Reason.NONE, "retry"),
        }
        action, label, confirmed, route, reason, consumed = cases[number]
        sender = WriterFacts("forge[bot]", "Bot", "write") if number == 59 else WRITER
        assert evaluate(action, label, confirmed, sender).route is route
        decision = evaluate(action, label, confirmed, sender)
        assert (decision.reason, decision.consumed_label) == (reason, consumed)
        if number == 57:
            assert evaluate("issues/labeled", "planning", True, WRITER).reason is Reason.NOT_A_HUMAN_EVENT
    elif number in (64, 65, 66, 67, 68):
        present = frozenset({StateLabel.NEEDS_CLARIFICATION, StateLabel.BLOCKED})
        if number == 64:
            assert after(present, StateEffect.keep()) == present
        elif number == 65:
            assert after({StateLabel.NEEDS_REVIEW}, StateEffect.clear()) == frozenset()
        elif number == 66:
            assert after(set(), StateEffect.set_(StateLabel.PLANNING)) == frozenset({StateLabel.PLANNING})
            assert after(
                {StateLabel.PLANNING, StateLabel.SPEC_REVIEW}, StateEffect.set_(StateLabel.BLOCKED)
            ) == frozenset({StateLabel.BLOCKED})
        elif number == 67:
            assert after(present, StateEffect.remove(StateLabel.NEEDS_CLARIFICATION)) == frozenset({StateLabel.BLOCKED})
        else:
            invalid = cast(StateEffectKind, object())
            assert after(present, StateEffect(invalid)) == present
    elif number == 69:
        assert [name(label) for label in StateLabel] == [
            "needs-clarification",
            "planning",
            "spec-review",
            "needs-review",
            "blocked",
        ]
    elif number == 70:
        with pytest.raises(ValueError):
            name(object())  # type: ignore[arg-type]
    elif number == 71:
        assert IN_PROGRESS_AT_START == frozenset(
            {StateLabel.NEEDS_CLARIFICATION, StateLabel.PLANNING, StateLabel.SPEC_REVIEW, StateLabel.NEEDS_REVIEW}
        )
        assert start_request(True, {StateLabel.BLOCKED}).outcome is Outcome.DISPATCH
    elif number == 72:
        tr = Transition.ignore(Reason.NOT_BLOCKED)
        assert tr.outcome is Outcome.IGNORED and tr.state == StateEffect.keep() and tr.dispatch is None
    elif number == 73:
        tr = Transition.block(Reason.RUN_ENDED)
        assert tr.outcome is Outcome.BLOCKED and tr.state == StateEffect.set_(StateLabel.BLOCKED)
    elif number == 74:
        tr = Transition.hold(StateEffect.clear(), remove_ready_for_dev=True)
        assert tr.outcome is Outcome.HOLD and tr.dispatch is None and tr.remove_ready_for_dev
    elif number == 75:
        tr = Transition.send(Stage.PLANNER, ResultThread.ISSUE, StateEffect.set_(StateLabel.PLANNING), True)
        assert tr.outcome is Outcome.DISPATCH and tr.dispatch is Stage.PLANNER and tr.remove_ready_for_dev
    elif number == 76:
        tr = Transition(Outcome.HOLD)
        assert (
            tr.reason,
            tr.dispatch,
            tr.thread,
            tr.state,
            tr.remove_ready_for_dev,
            tr.post_clarification_questions,
            tr.ensure_labels,
        ) == (Reason.NONE, None, ResultThread.ISSUE, StateEffect.keep(), False, False, False)


@pytest.mark.parametrize("number", range(1, 77), ids=[f"W{number}" for number in range(1, 77)])
def test_checklist_workflow_rule(number: int) -> None:
    _check(number)


@pytest.mark.parametrize(
    ("stage", "status", "expected"),
    [
        (
            Stage.BA,
            AgentStatus.COMPLETE,
            Transition.send(Stage.PLANNER, ResultThread.ISSUE, StateEffect.set_(StateLabel.PLANNING)),
        ),
        (Stage.PLANNER, AgentStatus.READY_FOR_REVIEW, Transition.hold(StateEffect.set_(StateLabel.SPEC_REVIEW), True)),
        (Stage.PLANNER, AgentStatus.READY_FOR_REVIEW, blocked(Reason.NO_PULL_REQUEST)),
        (Stage.CODER, AgentStatus.READY_FOR_REVIEW, Transition(Outcome.REVIEW, thread=ResultThread.PLAN_PULL_REQUEST)),
        (Stage.REVIEWER, AgentStatus.PASS, Transition.hold(StateEffect.set_(StateLabel.NEEDS_REVIEW))),
        (
            Stage.REVIEWER,
            AgentStatus.CHANGES_REQUESTED,
            Transition.send(Stage.PLANNER, ResultThread.PLAN_PULL_REQUEST, StateEffect.set_(StateLabel.PLANNING), True),
        ),
        (
            Stage.BA,
            AgentStatus.NEEDS_CLARIFICATION,
            Transition(
                Outcome.HOLD, state=StateEffect.set_(StateLabel.NEEDS_CLARIFICATION), post_clarification_questions=True
            ),
        ),
        (Stage.CODER, AgentStatus.BLOCKED, blocked(Reason.AGENT_BLOCKED)),
        (Stage.CODER, AgentStatus.NEEDS_CLARIFICATION, blocked(Reason.UNKNOWN_STATUS)),
        (Stage.REVIEWER, AgentStatus.COMPLETE, blocked(Reason.UNKNOWN_STATUS)),
    ],
)
def test_translated_after_run_rows(stage: Stage, status: AgentStatus, expected: Transition) -> None:
    plan_pr = not (
        stage is Stage.PLANNER and status is AgentStatus.READY_FOR_REVIEW and expected.reason is Reason.NO_PULL_REQUEST
    )
    assert after_run(run(stage, status, plan_pr=plan_pr)) == expected
