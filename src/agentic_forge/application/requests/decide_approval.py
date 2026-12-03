"""Read-only approval use case, from Requests/DecideApproval.cs:43-156."""

from agentic_forge.application.ports.agent_result_reader import AgentResultReader
from agentic_forge.application.ports.github_reader import GitHubReader
from agentic_forge.application.ports.issue_comment import IssueComment
from agentic_forge.application.ports.pull_request_info import PullRequestInfo
from agentic_forge.application.ports.request_ref import RequestRef
from agentic_forge.application.requests import approval_outcome
from agentic_forge.application.requests.plan_binding_refusal import PlanBindingRefusal
from agentic_forge.application.requests.plan_commit_claim import ABSENT, matches, read
from agentic_forge.domain.approval.approval_facts import ApprovalFacts
from agentic_forge.domain.approval.approval_policy import ApprovalPolicy
from agentic_forge.domain.approval.human_writer import is_authorised
from agentic_forge.domain.approval.plan_facts import PlanFacts
from agentic_forge.domain.text import ordinal_key
from agentic_forge.domain.workflow.agent_status import AgentStatus
from agentic_forge.domain.workflow.agent_statuses import parse
from agentic_forge.domain.workflow.reason import Reason
from agentic_forge.domain.workflow.result_trust import stage_of
from agentic_forge.domain.workflow.stage import Stage
from agentic_forge.domain.workflow.state_label import StateLabel
from agentic_forge.domain.workflow.state_labels import name as state_label_name


def execute(
    github: GitHubReader,
    results: AgentResultReader,
    policy: ApprovalPolicy,
    bot_login: str,
    request: RequestRef,
    approver: str,
) -> approval_outcome.ApprovalOutcome:
    """Gather approval facts in C# port order and evaluate the policy (DecideApproval.cs:59-96)."""
    for value, label in (
        (github, "github"),
        (results, "results"),
        (policy, "policy"),
        (bot_login, "bot_login"),
        (request, "request"),
        (approver, "approver"),
    ):
        if value is None:
            raise TypeError(f"{label} cannot be None")
    writer = github.get_writer(request.repository, approver)
    if not is_authorised(writer):
        return approval_outcome.ignored(Reason.SENDER_NOT_AUTHORISED)

    labels = github.get_labels(request)
    requester = "" if policy.allow_self_approval else github.get_requester(request)
    plan = github.find_open_plan_pull_request(request)
    planner = _latest_planner(github, request, plan, bot_login)
    changed = (
        github.get_changed_files(request.repository, plan.number)
        if plan is not None and policy.sensitive_paths.is_configured
        else None
    )
    role = github.get_role_name(request.repository, approver) if policy.sensitive_paths.is_configured else ""
    plan_facts = _plan_facts(results, planner) if planner is not None else None
    facts = ApprovalFacts(
        approver,
        state_label_name(StateLabel.SPEC_REVIEW) in labels,
        requester,
        plan is not None,
        plan_facts,
        None if changed is None else tuple(changed),
        role,
    )
    decision = policy.evaluate(facts)
    binding = _binding_refusal(planner, plan) if decision.is_approved else None
    return approval_outcome.decided(decision, facts, binding)


def _latest_planner(
    github: GitHubReader, request: RequestRef, plan: PullRequestInfo | None, bot_login: str
) -> IssueComment | None:
    """Choose newest trusted Planner comment with stable ties, per DecideApproval.cs:98-109."""
    comments = list(github.get_comments(request.repository, request.issue))
    if plan is not None:
        comments.extend(github.get_comments(request.repository, plan.number))
    candidates = [
        comment for comment in comments if comment.author == bot_login and stage_of(comment.body) is Stage.PLANNER
    ]
    return (
        max(enumerate(candidates), key=lambda pair: (ordinal_key(pair[1].created_at), pair[0]))[1]
        if candidates
        else None
    )


def _plan_facts(results: AgentResultReader, planner: IssueComment) -> PlanFacts:
    """Read only the selected planner and fail closed on a mismatch, per DecideApproval.cs:115-127."""
    reading = results.read(planner.body)
    if not reading.is_valid or reading.agent is None or reading.agent.lower() != "planner":
        return PlanFacts(AgentStatus.UNKNOWN, "", "", None)
    summary = reading.plan
    return PlanFacts(
        parse(reading.status),
        summary.app_tasks if summary is not None else "",
        summary.infra_tasks if summary is not None else "",
        tuple(summary.paths) if summary is not None and summary.paths is not None else None,
    )


def _binding_refusal(planner: IssueComment | None, plan: PullRequestInfo | None) -> PlanBindingRefusal | None:
    """Bind an accepted policy decision to the selected planner's claim, per DecideApproval.cs:140-152."""
    claim = read(planner.body) if planner is not None else ABSENT
    if not claim.is_present:
        return None
    if claim.is_malformed:
        return PlanBindingRefusal.PLAN_COMMIT_MALFORMED
    return None if plan is not None and matches(claim, plan.head_sha) else PlanBindingRefusal.PLAN_COMMIT_MISMATCH


class DecideApproval:
    """Injected approval use case, following DecideApproval.cs:48-84."""

    def __init__(
        self, github: GitHubReader, results: AgentResultReader, policy: ApprovalPolicy, bot_login: str
    ) -> None:
        """Store required dependencies, as DecideApproval.cs:48-54 requires."""
        for value, label in ((github, "github"), (results, "results"), (policy, "policy"), (bot_login, "bot_login")):
            if value is None:
                raise TypeError(f"{label} cannot be None")
        self._github = github
        self._results = results
        self._policy = policy
        self._bot_login = bot_login

    def execute(self, request: RequestRef, approver: str) -> approval_outcome.ApprovalOutcome:
        """Decide an approval; port errors propagate (DecideApproval.cs:59-96)."""
        return execute(self._github, self._results, self._policy, self._bot_login, request, approver)
