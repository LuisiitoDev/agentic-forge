"""Ordered approval policy from Approval/ApprovalPolicy.cs:13-65."""

from agentic_forge.domain.approval._declared_paths_rule import DeclaredPathsRule
from agentic_forge.domain.approval._infrastructure_tasks_rule import InfrastructureTasksRule
from agentic_forge.domain.approval._not_awaiting_approval_rule import NotAwaitingApprovalRule
from agentic_forge.domain.approval._plan_pull_request_rule import PlanPullRequestRule
from agentic_forge.domain.approval._plan_status_rule import PlanStatusRule
from agentic_forge.domain.approval._self_approval_rule import SelfApprovalRule
from agentic_forge.domain.approval._sensitive_approval_rule import SensitiveApprovalRule
from agentic_forge.domain.approval.approval_decision import ApprovalDecision
from agentic_forge.domain.approval.approval_facts import ApprovalFacts
from agentic_forge.domain.approval.approval_refusal import ApprovalRefusal
from agentic_forge.domain.approval.task_count import is_positive
from agentic_forge.domain.paths.sensitive_paths import SensitivePaths
from agentic_forge.domain.workflow.reason import Reason
from agentic_forge.domain.workflow.result_thread import ResultThread
from agentic_forge.domain.workflow.stage import Stage
from agentic_forge.domain.workflow.state_effect import StateEffect
from agentic_forge.domain.workflow.state_label import StateLabel
from agentic_forge.domain.workflow.transition import Transition


class ApprovalPolicy:
    """Apply approval rules in order; the first refusal decides the result."""

    def __init__(self, allow_self_approval_text: str | None, sensitive_paths_text: str | None) -> None:
        """Read the two settings, following ApprovalPolicy.cs:31-35."""
        self._allow_self_approval = allow_self_approval_text == "true"
        self._sensitive_paths = SensitivePaths(sensitive_paths_text)
        self._rules = (
            NotAwaitingApprovalRule(),
            SelfApprovalRule(),
            PlanPullRequestRule(),
            PlanStatusRule(),
            SensitiveApprovalRule(),
            DeclaredPathsRule(),
            InfrastructureTasksRule(),
        )

    @property
    def allow_self_approval(self) -> bool:
        """Whether exact text ``true`` enabled self-approval, as ApprovalPolicy.cs:33 specifies."""
        return self._allow_self_approval

    @property
    def sensitive_paths(self) -> SensitivePaths:
        """Configured sensitive prefixes, as ApprovalPolicy.cs:35 specifies."""
        return self._sensitive_paths

    def evaluate(self, facts: ApprovalFacts) -> ApprovalDecision:
        """Return the first refusal or accepted transition, as ApprovalPolicy.cs:45-48 specifies."""
        for rule in self._rules:
            decision = rule.refusal(facts, self)
            if decision is not None:
                return decision
        return self._accept(facts)

    @staticmethod
    def _accept(facts: ApprovalFacts) -> ApprovalDecision:
        """Choose Coder dispatch or NoApplicationTasks block, as ApprovalPolicy.cs:55-65 specifies."""
        if facts.plan is None:
            return ApprovalDecision.refused(ApprovalRefusal.NO_PLANNER_RESULT)
        if is_positive(facts.plan.app_tasks):
            transition = Transition.send(
                Stage.CODER,
                ResultThread.PLAN_PULL_REQUEST,
                StateEffect.remove(StateLabel.SPEC_REVIEW),
            )
        else:
            transition = Transition.block(Reason.NO_APPLICATION_TASKS)
        return ApprovalDecision.accepted(transition)
