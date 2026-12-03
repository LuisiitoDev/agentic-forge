"""Apply a domain transition through write ports, from Requests/ApplyTransition.cs:20-242."""

from agentic_forge.application.ports.agent_dispatch import AgentDispatch
from agentic_forge.application.ports.agent_dispatcher import AgentDispatcher
from agentic_forge.application.ports.agent_run_outcome import AgentRunOutcome
from agentic_forge.application.ports.agent_run_status import AgentRunStatus
from agentic_forge.application.ports.agent_wait import AgentWait
from agentic_forge.application.ports.github_reader import GitHubReader
from agentic_forge.application.ports.github_writer import GitHubWriter
from agentic_forge.application.ports.request_ref import RequestRef
from agentic_forge.application.requests import transition_texts
from agentic_forge.application.requests.apply_context import NONE, ApplyContext
from agentic_forge.application.requests.apply_kind import ApplyKind
from agentic_forge.application.requests.apply_outcome import ApplyOutcome
from agentic_forge.application.requests.label_edits import LabelEdits
from agentic_forge.domain.text import ordinal_key
from agentic_forge.domain.workflow.outcome import Outcome
from agentic_forge.domain.workflow.reason import Reason
from agentic_forge.domain.workflow.result_thread import ResultThread
from agentic_forge.domain.workflow.state_effect import StateEffect
from agentic_forge.domain.workflow.state_effect_kind import StateEffectKind
from agentic_forge.domain.workflow.state_label import StateLabel
from agentic_forge.domain.workflow.state_labels import name
from agentic_forge.domain.workflow.transition import Transition

_ALL_LABELS = ("forge", "ready-for-dev", "clarified", "retry")


class ApplyTransition:
    """Apply one transition and report its writes, per ApplyTransition.cs:38-242."""

    def __init__(self, reader: GitHubReader, writer: GitHubWriter, dispatcher: AgentDispatcher, bot_login: str) -> None:
        """Store required ports, with the C# constructor's null guards (lines 41-44)."""

        for value, label in (
            (reader, "reader"),
            (writer, "writer"),
            (dispatcher, "dispatcher"),
            (bot_login, "bot_login"),
        ):
            if value is None:
                raise TypeError(f"{label} cannot be None")
        self._reader = reader
        self._writer = writer
        self._dispatcher = dispatcher
        self._bot_login = bot_login

    def execute(
        self, request: RequestRef, transition: Transition, wait: AgentWait, context: ApplyContext | None = None
    ) -> ApplyOutcome:
        """Apply the transition synchronously, per ApplyTransition.cs:55-73."""

        if request is None:
            raise TypeError("request cannot be None")
        if transition is None:
            raise TypeError("transition cannot be None")
        if wait is None:
            raise TypeError("wait cannot be None")
        context = NONE if context is None else context
        if context.consumed_label not in (None, "clarified", "retry"):
            raise ValueError("Only the signal labels `clarified` and `retry` are consumed.")
        labels = LabelEdits(self._writer, request, self._reader.get_labels(request))
        try:
            return self._run(request, transition, wait, context, labels)
        except Exception:
            self._try_block(labels)
            raise

    def _run(
        self, request: RequestRef, transition: Transition, wait: AgentWait, context: ApplyContext, labels: LabelEdits
    ) -> ApplyOutcome:
        if context.consumed_label is not None:
            labels.remove(context.consumed_label)
        if transition.outcome is Outcome.IGNORED:
            return self._result(ApplyKind.IGNORED, labels, reason=transition.reason)

        plan = (
            self._reader.find_open_plan_pull_request(request)
            if transition.outcome is Outcome.DISPATCH and transition.thread is ResultThread.PLAN_PULL_REQUEST
            else None
        )
        if (
            transition.outcome is Outcome.DISPATCH
            and transition.thread is ResultThread.PLAN_PULL_REQUEST
            and plan is None
        ):
            return self._apply_blocked(request, labels, Reason.NO_PULL_REQUEST, context)

        already_set = self._shows_applied(transition.state, labels)
        if transition.ensure_labels:
            for label in (*_ALL_LABELS, *(name(item) for item in StateLabel)):
                self._writer.ensure_label(request.repository, label)
        if transition.remove_ready_for_dev:
            labels.remove("ready-for-dev")
        labels.apply(transition.state)

        if transition.outcome is Outcome.BLOCKED:
            body = transition_texts.blocked(transition.reason, request.issue, context)
            return self._comment_blocked(request, labels, body, transition.reason)
        if transition.outcome is Outcome.REVIEW:
            return self._result(ApplyKind.REVIEW_PENDING, labels)
        if transition.outcome is Outcome.HOLD:
            posted, present = (
                self._post_once(request, transition_texts.QUESTIONS)
                if transition.post_clarification_questions
                else (False, False)
            )
            return self._result(ApplyKind.HELD, labels, comment=(posted, present))

        if transition.dispatch is None:
            raise RuntimeError("Nullable object must have a value.")
        agent = transition.dispatch.name.lower()
        dispatch = AgentDispatch(
            agent,
            request,
            plan.number if plan is not None else request.issue,
            plan.number if plan is not None else None,
            f"forge/issue-{request.issue}" if plan is not None else None,
        )
        if already_set:
            return self._result(ApplyKind.ALREADY_DISPATCHED, labels, dispatch=dispatch)

        run = self._dispatcher.dispatch_and_await(dispatch, wait)
        if run.status is AgentRunStatus.COMPLETED:
            return self._result(ApplyKind.DISPATCHED, labels, dispatch=dispatch, run=run)
        body = (
            transition_texts.run_not_started(agent, request.repository, request.issue, context)
            if run.status is AgentRunStatus.NOT_STARTED
            else transition_texts.run_timed_out(agent, wait.timeout, context)
        )
        labels.apply(StateEffect.set_(StateLabel.BLOCKED))
        return self._comment_blocked(request, labels, body, Reason.NONE, run.status, dispatch)

    def _apply_blocked(
        self, request: RequestRef, labels: LabelEdits, reason: Reason, context: ApplyContext
    ) -> ApplyOutcome:
        labels.apply(StateEffect.set_(StateLabel.BLOCKED))
        return self._comment_blocked(request, labels, transition_texts.blocked(reason, request.issue, context), reason)

    def _comment_blocked(
        self,
        request: RequestRef,
        labels: LabelEdits,
        body: str,
        reason: Reason,
        run_failure: AgentRunStatus | None = None,
        dispatch: AgentDispatch | None = None,
    ) -> ApplyOutcome:
        comment = self._post_once(request, body)
        return self._result(
            ApplyKind.BLOCKED, labels, comment=comment, reason=reason, run_failure=run_failure, dispatch=dispatch
        )

    @staticmethod
    def _shows_applied(effect: StateEffect, labels: LabelEdits) -> bool:
        if effect.kind is StateEffectKind.SET:
            if effect.label is None:
                raise RuntimeError("Nullable object must have a value.")
            return labels.has(name(effect.label))
        if effect.kind is StateEffectKind.REMOVE:
            if effect.label is None:
                raise RuntimeError("Nullable object must have a value.")
            return not labels.has(name(effect.label))
        return False

    def _post_once(self, request: RequestRef, body: str) -> tuple[bool, bool]:
        comments = sorted(
            self._reader.get_comments(request.repository, request.issue), key=lambda item: ordinal_key(item.created_at)
        )
        last_other = -1
        for index, comment in enumerate(comments):
            if not _ordinal_equal(comment.author, self._bot_login) or not transition_texts.is_marked(comment.body):
                last_other = index
        if any(_ordinal_equal(comment.body, body) for comment in comments[last_other + 1 :]):
            return False, True
        self._writer.comment(request, body)
        return True, False

    def _try_block(self, labels: LabelEdits) -> None:
        try:
            labels.apply(StateEffect.set_(StateLabel.BLOCKED))
        except Exception:
            pass

    @staticmethod
    def _result(
        kind: ApplyKind,
        labels: LabelEdits,
        comment: tuple[bool, bool] = (False, False),
        reason: Reason = Reason.NONE,
        run_failure: AgentRunStatus | None = None,
        dispatch: AgentDispatch | None = None,
        run: AgentRunOutcome | None = None,
    ) -> ApplyOutcome:
        return ApplyOutcome(
            kind, reason, run_failure, tuple(labels.added), tuple(labels.removed), comment[0], comment[1], dispatch, run
        )


def _ordinal_equal(left: str | None, right: str | None) -> bool:
    """Compare UTF-16 code units, matching StringComparison.Ordinal."""

    if left is None or right is None:
        return left is right
    return left.encode("utf-16-be", "surrogatepass") == right.encode("utf-16-be", "surrogatepass")
