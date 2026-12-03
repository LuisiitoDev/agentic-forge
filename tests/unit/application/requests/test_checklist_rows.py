"""One separately identified application check for each checklist row."""

from collections.abc import Callable
from typing import cast

import pytest
from fakes.fake_github_reader import FakeGitHubReader
from fakes.fake_plan_branch_history import FakePlanBranchHistory
from fakes.fake_result_reader import FakeResultReader

from agentic_forge.application.ports.issue_comment import IssueComment
from agentic_forge.application.ports.plan_summary import PlanSummary
from agentic_forge.application.ports.pull_request_info import PullRequestInfo
from agentic_forge.application.ports.request_ref import RequestRef
from agentic_forge.application.requests.approval_verdict import ApprovalVerdict
from agentic_forge.application.requests.decide_approval import DecideApproval
from agentic_forge.application.requests.decide_approval import _binding_refusal as approval_binding_refusal
from agentic_forge.application.requests.decide_review_start import DecideReviewStart
from agentic_forge.application.requests.plan_binding_refusal import PlanBindingRefusal
from agentic_forge.application.requests.plan_commit_claim import matches, read
from agentic_forge.application.requests.review_start_verdict import ReviewStartVerdict
from agentic_forge.domain.approval.approval_facts import ApprovalFacts
from agentic_forge.domain.approval.approval_policy import ApprovalPolicy
from agentic_forge.domain.approval.approval_refusal import ApprovalRefusal
from agentic_forge.domain.approval.task_count import is_positive as task_count_positive
from agentic_forge.domain.approval.writer_facts import WriterFacts
from agentic_forge.domain.paths.sensitive_paths import SensitivePaths
from agentic_forge.domain.workflow.agent_status import AgentStatus
from agentic_forge.domain.workflow.agent_statuses import parse as parse_status
from agentic_forge.domain.workflow.reason import Reason
from agentic_forge.domain.workflow.result_thread import ResultThread
from agentic_forge.domain.workflow.stage import Stage
from agentic_forge.domain.workflow.state_effect import StateEffect
from agentic_forge.domain.workflow.state_label import StateLabel
from agentic_forge.domain.workflow.transition import Transition

BOT = "forge[bot]"
ALICE = "alice"
HEAD = "0123456789abcdef0123456789abcdef01234567"
OTHER = "fedcba9876543210fedcba9876543210fedcba98"
REQ = RequestRef("o/r", 12)
_UNSET = object()


def _comment(
    status: str = "ready-for-review",
    *,
    author: str | None = BOT,
    time: str = "10:00",
    claim: str | None = None,
    body: str | None = None,
) -> IssueComment:
    claim_line = "" if claim is None else f"\n\nPlan commit: {claim}\n"
    text = body if body is not None else f"## Planner result: {status}\n{claim_line}\n```json\n{{}}\n```\n"
    return IssueComment(author, f"2026-12-01T{time}:00Z", text)


def _approval(
    *,
    writer: WriterFacts | None = None,
    requester: str = "requester",
    self_approval: str | None = None,
    sensitive: str | None = None,
    labels: set[str] | None = None,
    plan: bool = True,
    head: str = HEAD,
    status: str = "ready-for-review",
    paths: list[str] | None | object = _UNSET,
    app: str = "1",
    infra: str = "0",
    changed: list[str] | None | object = _UNSET,
    role: str | None = "write",
    comments: list[IssueComment] | None = None,
    issue_comments: list[IssueComment] | None = None,
    agent_override: str | None = None,
) -> tuple[object, FakeGitHubReader, FakeResultReader]:
    github = FakeGitHubReader()
    github.labels.update(labels if labels is not None else {"forge", "spec-review", "ready-for-dev"})
    github.plan_pull_request = PullRequestInfo(7, head) if plan else None
    github.requester = requester
    github.writers[ALICE] = writer or WriterFacts(ALICE, "User", "write")
    if role is not None:
        github.roles[ALICE] = role
    if changed is not _UNSET:
        github.changed_files = changed  # type: ignore[assignment]
    elif sensitive is not None:
        github.changed_files = []
    if comments is not None:
        github.comments[7] = comments
    elif plan:
        github.comments[7] = [_comment(status)]
    if issue_comments is not None:
        github.comments[12] = issue_comments
    reader = FakeResultReader()
    resolved_paths = ["src/app/"] if paths is _UNSET else cast(list[str] | None, paths)
    reader.plan = PlanSummary(resolved_paths, app, infra)
    reader.agent_override = agent_override
    outcome = DecideApproval(github, reader, ApprovalPolicy(self_approval, sensitive), BOT).execute(REQ, ALICE)
    return outcome, github, reader


def _review(
    *,
    plan: bool = True,
    head: str = HEAD,
    changed: list[str] | None | object = _UNSET,
    paths: list[str] | None | object = _UNSET,
    status: str = "ready-for-review",
    author: str | None = BOT,
    sensitive: str | None = None,
    claim: str | None = None,
    relation: tuple[bool, bool] | None = None,
    comments: list[IssueComment] | None = None,
    issue_comments: list[IssueComment] | None = None,
    agent_override: str | None = None,
) -> tuple[object, FakeGitHubReader, FakeResultReader, FakePlanBranchHistory]:
    github = FakeGitHubReader()
    github.plan_pull_request = PullRequestInfo(7, head) if plan else None
    github.changed_files = ["src/app/a.cs"] if changed is _UNSET else cast(list[str] | None, changed)
    if comments is not None:
        github.comments[7] = comments
    elif plan and author is not None:
        github.comments[7] = [_comment(status, author=author, claim=claim)]
    elif plan and claim is not None:
        github.comments[7] = [_comment(status, author=author, claim=claim)]
    if issue_comments is not None:
        github.comments[12] = issue_comments
    reader = FakeResultReader()
    resolved_paths = ["src/app/"] if paths is _UNSET else cast(list[str] | None, paths)
    reader.plan = PlanSummary(resolved_paths, "1", "0")
    reader.agent_override = agent_override
    history = FakePlanBranchHistory()
    if relation is not None:
        from agentic_forge.application.ports.plan_branch_relation import PlanBranchRelation

        history.relation = PlanBranchRelation(*relation)
    outcome = DecideReviewStart(github, reader, history, SensitivePaths(sensitive), BOT).execute(REQ)
    return outcome, github, reader, history


def _raises(error_type: type[BaseException], call: Callable[[], object]) -> bool:
    try:
        call()
    except error_type:
        return True
    return False


class _TracingGithub(FakeGitHubReader):
    def __init__(self, trace: list[str]) -> None:
        super().__init__()
        self.trace = trace

    def get_writer(self, repository: str, login: str) -> WriterFacts:
        self.trace.append("writer")
        return super().get_writer(repository, login)

    def get_labels(self, request: RequestRef) -> set[str]:
        self.trace.append("labels")
        return super().get_labels(request)

    def get_requester(self, request: RequestRef) -> str:
        self.trace.append("requester")
        return super().get_requester(request)

    def find_open_plan_pull_request(self, request: RequestRef) -> PullRequestInfo | None:
        self.trace.append("plan")
        return super().find_open_plan_pull_request(request)

    def get_comments(self, repository: str, number: int) -> list[IssueComment]:
        self.trace.append(f"comments:{number}")
        return super().get_comments(repository, number)

    def get_changed_files(self, repository: str, pull_request: int) -> list[str] | None:
        self.trace.append("changed")
        return super().get_changed_files(repository, pull_request)

    def get_role_name(self, repository: str, login: str) -> str:
        self.trace.append("role")
        return super().get_role_name(repository, login)


class _TracingResultReader(FakeResultReader):
    def __init__(self, trace: list[str]) -> None:
        super().__init__()
        self.trace = trace

    def read(self, comment: str | None):
        self.trace.append("read")
        return super().read(comment)


def _approval_order() -> list[str]:
    trace: list[str] = []
    github = _TracingGithub(trace)
    github.labels.add("spec-review")
    github.plan_pull_request = PullRequestInfo(7, HEAD)
    github.writers[ALICE] = WriterFacts(ALICE, "User", "write")
    github.roles[ALICE] = "admin"
    github.changed_files = []
    github.comments[7] = [_comment()]
    reader = _TracingResultReader(trace)
    reader.plan = PlanSummary(["src/app/"], "1", "0")
    DecideApproval(github, reader, ApprovalPolicy(None, "infra/"), BOT).execute(REQ, ALICE)
    return trace


def _review_order() -> list[str]:
    trace: list[str] = []
    github = _TracingGithub(trace)
    github.plan_pull_request = PullRequestInfo(7, HEAD)
    github.changed_files = []
    github.comments[7] = [_comment()]
    reader = _TracingResultReader(trace)
    reader.plan = PlanSummary(["src/app/"], "1", "0")
    DecideReviewStart(github, reader, FakePlanBranchHistory(), SensitivePaths(None), BOT).execute(REQ)
    return trace


def _approval_issue_only_comments() -> list[str]:
    trace: list[str] = []
    github = _TracingGithub(trace)
    github.labels.add("spec-review")
    github.writers[ALICE] = WriterFacts(ALICE, "User", "write")
    github.comments[12] = [_comment()]
    reader = _TracingResultReader(trace)
    DecideApproval(github, reader, ApprovalPolicy(None, None), BOT).execute(REQ, ALICE)
    return trace


def _review_no_plan_trace() -> list[str]:
    trace: list[str] = []
    github = _TracingGithub(trace)
    DecideReviewStart(github, FakeResultReader(), FakePlanBranchHistory(), SensitivePaths(None), BOT).execute(REQ)
    return trace


def _approval_null_constructor_guards() -> bool:
    dependencies = (
        (None, FakeResultReader(), ApprovalPolicy(None, None), BOT),
        (FakeGitHubReader(), None, ApprovalPolicy(None, None), BOT),
        (FakeGitHubReader(), FakeResultReader(), None, BOT),
        (FakeGitHubReader(), FakeResultReader(), ApprovalPolicy(None, None), None),
    )
    return all(_raises(TypeError, lambda args=args: DecideApproval(*args)) for args in dependencies)


def _approval_null_execute_guard(approver: str | None) -> bool:
    trace: list[str] = []
    case = DecideApproval(_TracingGithub(trace), _TracingResultReader(trace), ApprovalPolicy(None, None), BOT)
    return _raises(TypeError, lambda: case.execute(None if approver is not None else REQ, approver)) and trace == []


def _review_null_constructor_guards() -> bool:
    dependencies = (
        (None, FakeResultReader(), FakePlanBranchHistory(), SensitivePaths(None), BOT),
        (FakeGitHubReader(), None, FakePlanBranchHistory(), SensitivePaths(None), BOT),
        (FakeGitHubReader(), FakeResultReader(), None, SensitivePaths(None), BOT),
        (FakeGitHubReader(), FakeResultReader(), FakePlanBranchHistory(), None, BOT),
        (FakeGitHubReader(), FakeResultReader(), FakePlanBranchHistory(), SensitivePaths(None), None),
    )
    return all(_raises(TypeError, lambda args=args: DecideReviewStart(*args)) for args in dependencies)


def _review_null_request_guard() -> bool:
    trace: list[str] = []
    case = DecideReviewStart(
        _TracingGithub(trace), FakeResultReader(), FakePlanBranchHistory(), SensitivePaths(None), BOT
    )
    return _raises(TypeError, lambda: case.execute(None)) and trace == []


def _approval_repeated_outcome_equal() -> bool:
    github = FakeGitHubReader()
    github.labels.add("spec-review")
    github.plan_pull_request = PullRequestInfo(7, HEAD)
    github.writers[ALICE] = WriterFacts(ALICE, "User", "write")
    github.comments[7] = [_comment()]
    reader = FakeResultReader()
    case = DecideApproval(github, reader, ApprovalPolicy(None, None), BOT)
    return case.execute(REQ, ALICE) == case.execute(REQ, ALICE)


def _ok(check: Callable[[], bool]) -> None:
    assert check()


@pytest.mark.parametrize(
    "check",
    [
        pytest.param(_approval_null_constructor_guards, id="E1"),
        pytest.param(lambda: _approval_null_execute_guard(ALICE), id="E2"),
        pytest.param(lambda: _approval_null_execute_guard(None), id="E3"),
        pytest.param(lambda: _approval(writer=WriterFacts(ALICE, "Bot", "write"))[1].calls == ["get_writer"], id="E4"),
        pytest.param(lambda: _approval(writer=WriterFacts(ALICE, "Bot", "write"))[0].next is None, id="E5"),
        pytest.param(
            lambda: all(
                _approval(writer=facts)[0].verdict is ApprovalVerdict.IGNORED
                for facts in (
                    WriterFacts("", "User", "write"),
                    WriterFacts(ALICE, None, "write"),
                    WriterFacts(ALICE, "User", None),
                )
            ),
            id="E6",
        ),
        pytest.param(
            lambda: _approval(writer=WriterFacts(ALICE, " Bot ", "write"))[0].verdict is ApprovalVerdict.IGNORED,
            id="E7",
        ),
        pytest.param(
            lambda: _approval(writer=WriterFacts(ALICE, "User", "maintain"))[0].verdict is ApprovalVerdict.IGNORED,
            id="E8",
        ),
        pytest.param(lambda: _approval(writer=WriterFacts(ALICE, "User", "admin"))[0].is_honoured, id="E9"),
        pytest.param(lambda: _approval(writer=WriterFacts(ALICE, " User ", " write "))[0].is_honoured, id="E10"),
        pytest.param(
            lambda: all(
                _approval(writer=facts)[0].verdict is ApprovalVerdict.IGNORED
                for facts in (
                    WriterFacts(ALICE, "user", "write"),
                    WriterFacts(ALICE, "User", "Write"),
                    WriterFacts(ALICE, "User", "Admin"),
                )
            ),
            id="E11",
        ),
        pytest.param(
            lambda: _approval(writer=WriterFacts(ALICE, None, None))[0].ignored_reason is Reason.SENDER_NOT_AUTHORISED,
            id="E12",
        ),
        pytest.param(lambda: _approval()[0].facts.spec_review_present, id="E13"),
        pytest.param(
            lambda: (
                _approval(labels={"spec-review"})[0].is_honoured
                and _approval(labels={"Spec-review"})[0].refusal is ApprovalRefusal.NOT_AWAITING_APPROVAL
            ),
            id="E14",
        ),
        pytest.param(lambda: _approval(labels=set())[0].refusal is ApprovalRefusal.NOT_AWAITING_APPROVAL, id="E15"),
        pytest.param(
            lambda: (
                [ApprovalPolicy(value, None).allow_self_approval for value in ("true", "True", " true", "1", None)]
                == [True, False, False, False, False]
            ),
            id="E16",
        ),
        pytest.param(lambda: "get_requester" in _approval(requester="ALICE")[1].calls, id="E17"),
        pytest.param(lambda: _approval(self_approval="true")[0].facts.requester == "", id="E18"),
        pytest.param(lambda: _approval(self_approval="true", requester=ALICE)[0].is_honoured, id="E19"),
        pytest.param(lambda: _approval(requester="")[0].refusal is ApprovalRefusal.REQUESTER_UNKNOWN, id="E20"),
    ],
)
def test_checklist_e01_e20(check: Callable[[], bool]) -> None:
    _ok(check)


@pytest.mark.parametrize(
    "check",
    [
        pytest.param(lambda: _approval(requester="ALICE")[0].refusal is ApprovalRefusal.SELF_APPROVAL, id="E21"),
        pytest.param(lambda: _approval(requester="alice ")[0].is_honoured, id="E22"),
        pytest.param(
            lambda: (
                _approval(labels=set(), requester=ALICE, plan=False)[0].refusal is ApprovalRefusal.NOT_AWAITING_APPROVAL
            ),
            id="E23",
        ),
        pytest.param(
            lambda: _approval(requester="requester", plan=False)[0].refusal is ApprovalRefusal.NO_PLAN_PULL_REQUEST,
            id="E24",
        ),
        pytest.param(
            lambda: (
                _approval(plan=False)[0].refusal is ApprovalRefusal.NO_PLAN_PULL_REQUEST
                and "get_requester" in _approval(plan=False)[1].calls
            ),
            id="E25",
        ),
        pytest.param(lambda: "comments:12" in _approval_issue_only_comments(), id="E26"),
        pytest.param(
            lambda: (
                _approval_issue_only_comments().count("comments:12") == 1
                and "comments:7" not in _approval_issue_only_comments()
            ),
            id="E27",
        ),
        pytest.param(
            lambda: (
                _approval(comments=[_comment(author="forge[bot] ")])[0].refusal is ApprovalRefusal.NO_PLANNER_RESULT
            ),
            id="E28",
        ),
        pytest.param(
            lambda: (
                _approval(comments=[_comment(body=" ## Planner result: ready-for-review")])[0].refusal
                is ApprovalRefusal.NO_PLANNER_RESULT
            ),
            id="E29",
        ),
        pytest.param(
            lambda: (
                _approval(comments=[_comment("blocked", time="09:00"), _comment("ready-for-review", time="11:00")])[
                    0
                ].is_honoured
            ),
            id="E30",
        ),
        pytest.param(
            lambda: (
                _approval(comments=[_comment("ready-for-review"), _comment("blocked", author="mallory", time="11:00")])[
                    0
                ].is_honoured
            ),
            id="E31",
        ),
        pytest.param(
            lambda: (
                _approval(
                    issue_comments=[_comment("ready-for-review", time="10:00")],
                    comments=[_comment("blocked", time="10:00")],
                )[0].refusal
                is ApprovalRefusal.PLAN_NOT_READY_FOR_REVIEW
            ),
            id="E32",
        ),
        pytest.param(lambda: _approval(comments=[])[0].refusal is ApprovalRefusal.NO_PLANNER_RESULT, id="E33"),
        pytest.param(lambda: _approval(comments=[_comment(author="mallory")])[2].reads == [], id="E34"),
        pytest.param(lambda: len(_approval()[2].reads) == 1, id="E35"),
        pytest.param(
            lambda: (
                _approval(comments=[_comment(body="## Planner result: ready-for-review\nMALFORMED")])[0].refusal
                is ApprovalRefusal.PLAN_NOT_READY_FOR_REVIEW
            ),
            id="E36",
        ),
        pytest.param(
            lambda: (
                _approval(agent_override="planner")[0].facts.plan.status is AgentStatus.READY_FOR_REVIEW
                and _approval(agent_override="coder")[0].facts.plan.status is AgentStatus.UNKNOWN
            ),
            id="E37",
        ),
        pytest.param(
            lambda: _approval()[0].facts.plan.app_tasks == "1" and _approval()[0].facts.plan.infra_tasks == "0",
            id="E38",
        ),
        pytest.param(
            lambda: (
                parse_status("ready-for-review") is AgentStatus.READY_FOR_REVIEW
                and parse_status("Ready-For-Review") is AgentStatus.UNKNOWN
            ),
            id="E39",
        ),
        pytest.param(
            lambda: all(
                _approval(status=status)[0].refusal is ApprovalRefusal.PLAN_NOT_READY_FOR_REVIEW
                for status in (
                    "needs-clarification",
                    "blocked",
                    "complete",
                    "pass",
                    "changes-requested",
                    "Ready-For-Review",
                )
            ),
            id="E40",
        ),
    ],
)
def test_checklist_e21_e40(check: Callable[[], bool]) -> None:
    _ok(check)


@pytest.mark.parametrize(
    "check",
    [
        pytest.param(
            lambda: _approval(sensitive="infra/", changed=[])[1].calls.count("get_changed_files") == 1, id="E41"
        ),
        pytest.param(lambda: _approval(sensitive="infra/")[1].calls.count("get_role_name") == 1, id="E42"),
        pytest.param(
            lambda: SensitivePaths(" , \n").is_configured and _approval(sensitive=" , \n")[0].is_honoured, id="E43"
        ),
        pytest.param(
            lambda: SensitivePaths("in fra, ./INFRA/\n").hits(["infra/a", "infrastructure/a"]) == ["infra/a"], id="E44"
        ),
        pytest.param(
            lambda: (
                SensitivePaths("infra").hits(["infrastructure/x", "infra/x", "src/../x", ""]) == ["infra/x", "src/../x"]
            ),
            id="E45",
        ),
        pytest.param(
            lambda: _approval(sensitive="infra/", changed=None)[0].refusal is ApprovalRefusal.PLAN_PATHS_UNREADABLE,
            id="E46",
        ),
        pytest.param(
            lambda: (
                _approval(sensitive="infra/", paths=None, changed=[])[0].refusal
                is ApprovalRefusal.PLAN_PATHS_UNREADABLE
            ),
            id="E47",
        ),
        pytest.param(
            lambda: (
                _approval(sensitive="infra/", paths=["infra/z", "infra/a", "infra/a"], changed=["infra/z"])[
                    0
                ].policy.sensitive_paths
                == ("infra/a", "infra/z")
            ),
            id="E48",
        ),
        pytest.param(
            lambda: (
                _approval(sensitive="infra/", paths=["infra/a"], changed=[], role="write")[0].refusal
                is ApprovalRefusal.SENSITIVE_NEEDS_ADMIN_OR_MAINTAIN
            ),
            id="E49",
        ),
        pytest.param(
            lambda: _approval(sensitive="infra/", paths=["infra/a"], changed=[], role="admin")[0].is_honoured, id="E50"
        ),
        pytest.param(
            lambda: (
                _approval(sensitive="infra/", paths=["infra/a"], changed=[], role=None)[0].refusal
                is ApprovalRefusal.SENSITIVE_NEEDS_ADMIN_OR_MAINTAIN
            ),
            id="E51",
        ),
        pytest.param(
            lambda: (
                _approval(sensitive="infra/", paths=["infra/a"], changed=[], role="Admin")[0].refusal
                is ApprovalRefusal.SENSITIVE_NEEDS_ADMIN_OR_MAINTAIN
            ),
            id="E52",
        ),
        pytest.param(
            lambda: _approval(sensitive="infra/", paths=["src/a"], changed=[], role="nobody")[0].is_honoured, id="E53"
        ),
        pytest.param(lambda: _approval(paths=["", " \t"])[0].refusal is ApprovalRefusal.NO_DECLARED_PATHS, id="E54"),
        pytest.param(
            lambda: (
                _approval(sensitive="infra/", paths=[], changed=["infra/x"])[0].refusal
                is ApprovalRefusal.SENSITIVE_NEEDS_ADMIN_OR_MAINTAIN
            ),
            id="E55",
        ),
        pytest.param(lambda: _approval(infra="2")[0].refusal is ApprovalRefusal.INFRASTRUCTURE_TASKS, id="E56"),
        pytest.param(
            lambda: (
                [task_count_positive(x) for x in (None, "", "x", "00", "2", "007", " 2")]
                == [False, False, False, False, True, True, False]
            ),
            id="E57",
        ),
        pytest.param(
            lambda: (
                ApprovalPolicy._accept(ApprovalFacts(ALICE, True, "requester", True, None, None, "")).refusal
                is ApprovalRefusal.NO_PLANNER_RESULT
            ),
            id="E58",
        ),
        pytest.param(
            lambda: (
                _approval()[0].next
                == Transition.send(
                    Stage.CODER, ResultThread.PLAN_PULL_REQUEST, StateEffect.remove(StateLabel.SPEC_REVIEW)
                )
            ),
            id="E59",
        ),
        pytest.param(lambda: _approval(app="0")[0].next == Transition.block(Reason.NO_APPLICATION_TASKS), id="E60"),
        pytest.param(
            lambda: (
                _approval(labels=set(), requester=ALICE, plan=False)[0].refusal is ApprovalRefusal.NOT_AWAITING_APPROVAL
            ),
            id="E61",
        ),
    ],
)
def test_checklist_e41_e61(check: Callable[[], bool]) -> None:
    _ok(check)


@pytest.mark.parametrize(
    "check",
    [
        pytest.param(
            lambda: _approval(comments=[_comment("ready-for-review", claim=OTHER)], labels=set())[0].binding is None,
            id="E62",
        ),
        pytest.param(lambda: approval_binding_refusal(None, None) is None, id="E63"),
        pytest.param(lambda: _approval()[0].binding is None, id="E64"),
        pytest.param(
            lambda: _approval(comments=[_comment(claim="bad")])[0].binding is PlanBindingRefusal.PLAN_COMMIT_MALFORMED,
            id="E65",
        ),
        pytest.param(lambda: _approval(comments=[_comment(claim=HEAD)])[0].is_honoured, id="E66"),
        pytest.param(
            lambda: approval_binding_refusal(_comment(claim=HEAD), None) is PlanBindingRefusal.PLAN_COMMIT_MISMATCH,
            id="E67",
        ),
        pytest.param(
            lambda: (
                lambda o: (
                    o.verdict is ApprovalVerdict.REFUSED
                    and o.policy.is_approved
                    and o.refusal is None
                    and o.removes_ready_for_dev
                    and o.next is None
                )
            )(_approval(comments=[_comment(claim=OTHER)])[0]),
            id="E68",
        ),
        pytest.param(
            lambda: (
                _approval(comments=[_comment(claim=HEAD)], head="")[0].binding
                is PlanBindingRefusal.PLAN_COMMIT_MISMATCH
            ),
            id="E69",
        ),
        pytest.param(lambda: matches(read(f"heading\nPlan commit: {HEAD.upper()}"), HEAD), id="E70"),
        pytest.param(
            lambda: (
                _approval(comments=[_comment(claim=OTHER, time="10:00"), _comment(claim=HEAD, time="11:00")])[
                    0
                ].is_honoured
            ),
            id="E71",
        ),
        pytest.param(
            lambda: (
                _approval(
                    comments=[
                        _comment(
                            body=f"## Planner result: ready-for-review\n\n```json\n{{}}\n```\nPlan commit: {OTHER}"
                        )
                    ]
                )[0].is_honoured
            ),
            id="E72",
        ),
        pytest.param(
            lambda: (
                _approval(comments=[_comment(), _comment(claim=OTHER, author="mallory", time="11:00")])[0].is_honoured
            ),
            id="E73",
        ),
        pytest.param(
            lambda: approval_binding_refusal(_comment(claim=HEAD), PullRequestInfo(7, HEAD)) is None, id="E74"
        ),
        pytest.param(
            lambda: (
                [
                    o.verdict
                    for o in (
                        _approval(writer=WriterFacts(ALICE, "Bot", "write"))[0],
                        _approval(labels=set())[0],
                        _approval()[0],
                    )
                ]
                == [ApprovalVerdict.IGNORED, ApprovalVerdict.REFUSED, ApprovalVerdict.HONOURED]
            ),
            id="E75",
        ),
        pytest.param(lambda: _approval(comments=[_comment(claim=OTHER)])[0].refusal is None, id="E76"),
        pytest.param(lambda: _approval(comments=[_comment(claim=OTHER)])[0].next is None, id="E77"),
        pytest.param(
            lambda: (
                _approval(comments=[_comment(claim=OTHER)])[0].removes_ready_for_dev
                and not _approval()[0].removes_ready_for_dev
                and not _approval(writer=WriterFacts(ALICE, "Bot", "write"))[0].removes_ready_for_dev
            ),
            id="E78",
        ),
        pytest.param(lambda: len(ApprovalVerdict) == 3 and ApprovalVerdict.HONOURED.name == "HONOURED", id="E79"),
        pytest.param(_approval_repeated_outcome_equal, id="E80"),
        pytest.param(lambda: "writer" not in str(__import__("inspect").signature(DecideApproval)), id="E81"),
        pytest.param(
            lambda: (
                _approval_order()
                == ["writer", "labels", "requester", "plan", "comments:12", "comments:7", "changed", "role", "read"]
            ),
            id="E82",
        ),
        pytest.param(lambda: {item.name for item in ApprovalVerdict} == {"HONOURED", "REFUSED", "IGNORED"}, id="E83"),
    ],
)
def test_checklist_e62_e83(check: Callable[[], bool]) -> None:
    _ok(check)


@pytest.mark.parametrize(
    "check",
    [
        pytest.param(_review_null_constructor_guards, id="E84"),
        pytest.param(_review_null_request_guard, id="E85"),
        pytest.param(lambda: _review_no_plan_trace() == ["plan"], id="E86"),
        pytest.param(
            lambda: (
                (
                    lambda o: (
                        o.verdict is ReviewStartVerdict.BLOCKED
                        and o.no_plan_reason is Reason.NO_PLAN_PULL_REQUEST_FOR_REVIEW
                        and o.gate is None
                        and o.facts is None
                        and o.binding is None
                        and o.files == ()
                        and o.next == Transition.block(Reason.NO_PLAN_PULL_REQUEST_FOR_REVIEW)
                        and o.reason is Reason.NO_PLAN_PULL_REQUEST_FOR_REVIEW
                    )
                )(_review(plan=False)[0])
                and _review_no_plan_trace() == ["plan"]
            ),
            id="E87",
        ),
        pytest.param(lambda: _review_order() == ["plan", "changed", "comments:12", "comments:7", "read"], id="E88"),
        pytest.param(lambda: _review_order()[2:4] == ["comments:12", "comments:7"], id="E89"),
        pytest.param(
            lambda: _review(comments=[_comment(author="mallory"), _comment()])[2].reads == [_comment().body], id="E90"
        ),
        pytest.param(
            lambda: (
                _review(
                    issue_comments=[_comment("blocked", time="10:00")],
                    comments=[_comment("ready-for-review", time="10:00")],
                )[2].reads
                == [_comment().body]
            ),
            id="E91",
        ),
        pytest.param(
            lambda: (
                _review(author="mallory")[0].reason is Reason.PLAN_UNREADABLE
                and _review(author="mallory")[2].reads == []
            ),
            id="E92",
        ),
        pytest.param(lambda: _review(comments=[])[0].reason is Reason.PLAN_UNREADABLE, id="E93"),
        pytest.param(lambda: _review(changed=None)[2].reads == [_comment().body], id="E94"),
        pytest.param(
            lambda: (
                _review(comments=[_comment(body="## Planner result: ready-for-review\nMALFORMED")])[0].reason
                is Reason.PLAN_UNREADABLE
            ),
            id="E95",
        ),
        pytest.param(lambda: _review(agent_override="coder")[0].reason is Reason.PLAN_UNREADABLE, id="E96"),
        pytest.param(lambda: _review(paths=None)[0].reason is Reason.PLAN_UNREADABLE, id="E97"),
        pytest.param(
            lambda: (
                _review(paths=[], changed=["src/app/a.cs", ".forge/requests/12/n.md"])[0].files == ("src/app/a.cs",)
            ),
            id="E98",
        ),
        pytest.param(lambda: _review(status="blocked")[0].is_allowed, id="E99"),
    ],
)
def test_checklist_e84_e99(check: Callable[[], bool]) -> None:
    _ok(check)


@pytest.mark.parametrize(
    "check",
    [
        pytest.param(
            lambda: (
                lambda o: (
                    o.verdict is ReviewStartVerdict.ALLOWED
                    and o.next.dispatch is Stage.REVIEWER
                    and o.next.thread is ResultThread.PLAN_PULL_REQUEST
                    and o.files == ()
                    and o.binding is None
                )
            )(_review()[0]),
            id="E119",
        ),
        pytest.param(
            lambda: (
                lambda o: (
                    o.verdict is ReviewStartVerdict.BLOCKED
                    and not o.is_allowed
                    and o.next.reason is o.reason
                    and o.binding is None
                    and o.facts is not None
                )
            )(_review(changed=["docs/x"])[0]),
            id="E120",
        ),
        pytest.param(
            lambda: _review(changed=["docs/x"], claim=OTHER, relation=(False, False))[3].queries == [], id="E121"
        ),
        pytest.param(lambda: _review()[3].queries == [], id="E122"),
        pytest.param(
            lambda: (
                lambda o: (
                    o.binding is PlanBindingRefusal.PLAN_COMMIT_MALFORMED and o.next is None and o.reason is Reason.NONE
                )
            )(_review(claim="bad")[0]),
            id="E123",
        ),
        pytest.param(
            lambda: _review(claim=HEAD.upper())[0].is_allowed and _review(claim=HEAD.upper())[3].queries == [],
            id="E124",
        ),
        pytest.param(
            lambda: _review(claim=OTHER, relation=(True, True))[3].queries == [("o/r", OTHER, HEAD)], id="E125"
        ),
        pytest.param(lambda: _review(claim=OTHER)[0].binding is PlanBindingRefusal.HISTORY_UNREADABLE, id="E126"),
        pytest.param(
            lambda: _review(claim=OTHER, relation=(False, True))[0].binding is PlanBindingRefusal.NOT_DESCENDANT,
            id="E127",
        ),
        pytest.param(
            lambda: _review(claim=OTHER, relation=(True, False))[0].binding is PlanBindingRefusal.COMMITS_BY_OTHERS,
            id="E128",
        ),
        pytest.param(lambda: _review(claim=OTHER, relation=(True, True))[0].is_allowed, id="E129"),
        pytest.param(
            lambda: (
                lambda o: (
                    o.binding is PlanBindingRefusal.COMMITS_BY_OTHERS
                    and o.next is None
                    and o.reason is Reason.NONE
                    and o.files == ()
                )
            )(_review(claim=OTHER, relation=(True, False))[0]),
            id="E130",
        ),
        pytest.param(
            lambda: _review(head="", claim=OTHER, relation=(False, False))[3].queries == [("o/r", OTHER, "")], id="E131"
        ),
        pytest.param(
            lambda: _review(claim=OTHER.upper(), relation=(False, False))[3].queries == [("o/r", OTHER.upper(), HEAD)],
            id="E132",
        ),
        pytest.param(
            lambda: (
                _review(claim=OTHER, relation=(False, False))[0].binding is not PlanBindingRefusal.PLAN_COMMIT_MISMATCH
            ),
            id="E133",
        ),
        pytest.param(
            lambda: (
                {verdict.name for verdict in ReviewStartVerdict} == {"ALLOWED", "BLOCKED"} and _review()[0].is_allowed
            ),
            id="E134",
        ),
        pytest.param(
            lambda: (lambda a, b: (a.verdict, a.next, a.files, a.binding) == (b.verdict, b.next, b.files, b.binding))(
                _review()[0], _review()[0]
            ),
            id="E135",
        ),
        pytest.param(lambda: _review()[0].facts.issue == "12", id="E136"),
        pytest.param(lambda: _review(plan=False)[0].facts is None, id="E137"),
        pytest.param(lambda: _review(plan=False)[0].files == (), id="E138"),
        pytest.param(lambda: "writer" not in str(__import__("inspect").signature(DecideReviewStart)), id="E139"),
        pytest.param(
            lambda: _raises(
                LookupError,
                lambda: DecideReviewStart(
                    _RaisingReviewGithub(), FakeResultReader(), FakePlanBranchHistory(), SensitivePaths(None), BOT
                ).execute(REQ),
            ),
            id="E140",
        ),
    ],
)
def test_checklist_e119_e140(check: Callable[[], bool]) -> None:
    _ok(check)


class _RaisingReviewGithub(FakeGitHubReader):
    def find_open_plan_pull_request(self, request: RequestRef) -> PullRequestInfo | None:
        raise LookupError("cancelled by port")
