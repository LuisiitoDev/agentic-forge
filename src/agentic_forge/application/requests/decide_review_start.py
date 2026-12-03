"""Read-only review start use case, from Requests/DecideReviewStart.cs:48-140."""

from agentic_forge.application.ports.agent_result_reader import AgentResultReader
from agentic_forge.application.ports.github_reader import GitHubReader
from agentic_forge.application.ports.issue_comment import IssueComment
from agentic_forge.application.ports.plan_branch_history import PlanBranchHistory
from agentic_forge.application.ports.pull_request_info import PullRequestInfo
from agentic_forge.application.ports.request_ref import RequestRef
from agentic_forge.application.requests import review_start_outcome
from agentic_forge.application.requests.plan_binding_refusal import PlanBindingRefusal
from agentic_forge.application.requests.plan_commit_claim import ABSENT, matches, read
from agentic_forge.domain.paths.review_facts import ReviewFacts
from agentic_forge.domain.paths.review_gate import evaluate as evaluate_review_gate
from agentic_forge.domain.paths.sensitive_paths import SensitivePaths
from agentic_forge.domain.text import ordinal_key
from agentic_forge.domain.workflow.outcome import Outcome
from agentic_forge.domain.workflow.result_trust import stage_of
from agentic_forge.domain.workflow.stage import Stage


def execute(
    github: GitHubReader,
    results: AgentResultReader,
    history: PlanBranchHistory,
    sensitive: SensitivePaths,
    bot_login: str,
    request: RequestRef,
) -> review_start_outcome.ReviewStartOutcome:
    """Gather gate facts, then check plan binding only after the gate allows (DecideReviewStart.cs:61-81)."""
    for value, label in (
        (github, "github"),
        (results, "results"),
        (history, "history"),
        (sensitive, "sensitive"),
        (bot_login, "bot_login"),
        (request, "request"),
    ):
        if value is None:
            raise TypeError(f"{label} cannot be None")
    plan = github.find_open_plan_pull_request(request)
    if plan is None:
        return review_start_outcome.no_plan_pull_request()
    changed = github.get_changed_files(request.repository, plan.number)
    planner = _latest_planner(github, request, plan, bot_login)
    approved = _approved_paths(results, planner)
    facts = ReviewFacts(None if changed is None else tuple(changed), approved, str(request.issue), sensitive)
    gate = evaluate_review_gate(facts)
    binding = _binding_refusal(history, request, planner, plan) if gate.next.outcome is Outcome.DISPATCH else None
    return review_start_outcome.decided(gate, facts, binding)


def _latest_planner(
    github: GitHubReader, request: RequestRef, plan: PullRequestInfo, bot_login: str
) -> IssueComment | None:
    """Choose newest trusted Planner comment with stable ties, per DecideReviewStart.cs:84-95."""
    comments = list(github.get_comments(request.repository, request.issue))
    comments.extend(github.get_comments(request.repository, plan.number))
    candidates = [
        comment for comment in comments if comment.author == bot_login and stage_of(comment.body) is Stage.PLANNER
    ]
    return (
        max(enumerate(candidates), key=lambda pair: (ordinal_key(pair[1].created_at), pair[0]))[1]
        if candidates
        else None
    )


def _approved_paths(results: AgentResultReader, planner: IssueComment | None) -> tuple[str, ...] | None:
    """Return accepted Planner paths only, per DecideReviewStart.cs:97-104."""
    if planner is None:
        return None
    reading = results.read(planner.body)
    if not reading.is_valid or reading.agent is None or reading.agent.lower() != "planner":
        return None
    return tuple(reading.plan.paths) if reading.plan is not None and reading.plan.paths is not None else None


def _binding_refusal(
    history: PlanBranchHistory, request: RequestRef, planner: IssueComment | None, plan: PullRequestInfo
) -> PlanBindingRefusal | None:
    """Check optional plan commit ancestry, per DecideReviewStart.cs:107-138."""
    claim = read(planner.body) if planner is not None else ABSENT
    if not claim.is_present:
        return None
    if claim.is_malformed:
        return PlanBindingRefusal.PLAN_COMMIT_MALFORMED
    if matches(claim, plan.head_sha):
        return None
    relation = history.get_relation(request.repository, claim.sha or "", plan.head_sha)
    if relation is None:
        return PlanBindingRefusal.HISTORY_UNREADABLE
    if not relation.plan_commit_is_ancestor:
        return PlanBindingRefusal.NOT_DESCENDANT
    return None if relation.only_engine_commits_since else PlanBindingRefusal.COMMITS_BY_OTHERS


class DecideReviewStart:
    """Injected, read-only review start use case, following DecideReviewStart.cs:51-80."""

    def __init__(
        self,
        github: GitHubReader,
        results: AgentResultReader,
        history: PlanBranchHistory,
        sensitive: SensitivePaths,
        bot_login: str,
    ) -> None:
        """Store required dependencies, as DecideReviewStart.cs:51-61 requires."""
        for value, label in (
            (github, "github"),
            (results, "results"),
            (history, "history"),
            (sensitive, "sensitive"),
            (bot_login, "bot_login"),
        ):
            if value is None:
                raise TypeError(f"{label} cannot be None")
        self._github = github
        self._results = results
        self._history = history
        self._sensitive = sensitive
        self._bot_login = bot_login

    def execute(self, request: RequestRef) -> review_start_outcome.ReviewStartOutcome:
        """Decide whether the Reviewer may start; port errors propagate (DecideReviewStart.cs:63-80)."""
        return execute(self._github, self._results, self._history, self._sensitive, self._bot_login, request)
