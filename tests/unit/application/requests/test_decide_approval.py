"""Translations of DecideApprovalTests.cs (all facts and theory cases)."""

import pytest
from fakes.fake_github_reader import FakeGitHubReader
from fakes.fake_result_reader import FakeResultReader

from agentic_forge.application.ports.issue_comment import IssueComment
from agentic_forge.application.ports.plan_summary import PlanSummary
from agentic_forge.application.ports.pull_request_info import PullRequestInfo
from agentic_forge.application.ports.request_ref import RequestRef
from agentic_forge.application.requests.approval_verdict import ApprovalVerdict
from agentic_forge.application.requests.decide_approval import DecideApproval
from agentic_forge.application.requests.plan_binding_refusal import PlanBindingRefusal
from agentic_forge.domain.approval.approval_policy import ApprovalPolicy
from agentic_forge.domain.approval.approval_refusal import ApprovalRefusal
from agentic_forge.domain.approval.writer_facts import WriterFacts
from agentic_forge.domain.workflow.reason import Reason
from agentic_forge.domain.workflow.result_thread import ResultThread
from agentic_forge.domain.workflow.stage import Stage
from agentic_forge.domain.workflow.state_effect import StateEffect
from agentic_forge.domain.workflow.state_label import StateLabel
from agentic_forge.domain.workflow.transition import Transition

BOT = "forge[bot]"
APPROVER = "alice"
ISSUE = 12
PLAN_PR = 7
HEAD = "0123456789abcdef0123456789abcdef01234567"
OTHER_HEAD = "fedcba9876543210fedcba9876543210fedcba98"
REQUEST = RequestRef("o/r", ISSUE)


def planner(status: str, time: str, author: str | None = BOT, commit_line: str | None = None) -> IssueComment:
    claim = "" if commit_line is None else f"\n{commit_line}\n"
    body = f"## Planner result: {status}\n{claim}\n```json\n{{}}\n```\n"
    return IssueComment(author, f"2026-12-01T{time}:00Z", body)


def commit(sha: str) -> str:
    return f"Plan commit: {sha}"


@pytest.fixture
def context() -> tuple[FakeGitHubReader, FakeResultReader]:
    github = FakeGitHubReader()
    github.labels.update({"forge", "spec-review", "ready-for-dev"})
    github.plan_pull_request = PullRequestInfo(PLAN_PR, HEAD)
    github.writers[APPROVER] = WriterFacts(APPROVER, "User", "write")
    github.roles[APPROVER] = "write"
    github.comments[PLAN_PR] = [planner("ready-for-review", "10:00")]
    return github, FakeResultReader()


def decide(
    context: tuple[FakeGitHubReader, FakeResultReader], policy: ApprovalPolicy | None = None, approver: str = APPROVER
):
    github, reader = context
    return DecideApproval(github, reader, policy or ApprovalPolicy(None, None), BOT).execute(REQUEST, approver)


def assert_refused(outcome, refusal: ApprovalRefusal) -> None:
    assert outcome.verdict is ApprovalVerdict.REFUSED
    assert outcome.refusal is refusal
    assert outcome.binding is None
    assert outcome.removes_ready_for_dev
    assert not outcome.is_honoured


def test_writer_who_did_not_open_request_is_honoured_and_coder_runs(context) -> None:
    outcome = decide(context)
    assert outcome.is_honoured
    assert not outcome.removes_ready_for_dev
    assert outcome.next == Transition.send(
        Stage.CODER, ResultThread.PLAN_PULL_REQUEST, StateEffect.remove(StateLabel.SPEC_REVIEW)
    )


@pytest.mark.parametrize(
    ("account_type", "permission"),
    [("Bot", "write"), ("User", "read"), ("User", "triage"), ("User", "maintain"), ("User", None), (None, "write")],
)
def test_non_human_writer_is_ignored_without_more_reads(context, account_type, permission) -> None:
    github, reader = context
    github.writers[APPROVER] = WriterFacts(APPROVER, account_type, permission)
    outcome = decide(context)
    assert outcome.verdict is ApprovalVerdict.IGNORED
    assert outcome.ignored_reason is Reason.SENDER_NOT_AUTHORISED
    assert outcome.policy is None and outcome.facts is None
    assert not outcome.removes_ready_for_dev and outcome.next is None
    assert github.calls == ["get_writer"]
    assert reader.reads == []


def test_failed_writer_lookup_is_ignored(context) -> None:
    assert decide(context, approver="stranger").verdict is ApprovalVerdict.IGNORED


def test_admin_writer_is_authorised(context) -> None:
    context[0].writers[APPROVER] = WriterFacts(APPROVER, "User", "admin")
    assert decide(context).is_honoured


def test_requester_cannot_approve_own_plan_case_insensitively(context) -> None:
    context[0].requester = "ALICE"
    assert_refused(decide(context), ApprovalRefusal.SELF_APPROVAL)


def test_unknown_requester_fails_closed(context) -> None:
    context[0].requester = ""
    assert_refused(decide(context), ApprovalRefusal.REQUESTER_UNKNOWN)


def test_self_approval_setting_skips_requester_read(context) -> None:
    context[0].requester = APPROVER
    outcome = decide(context, ApprovalPolicy("true", None))
    assert outcome.is_honoured
    assert "get_requester" not in context[0].calls


def test_request_not_awaiting_approval_is_refused(context) -> None:
    context[0].labels.remove("spec-review")
    assert_refused(decide(context), ApprovalRefusal.NOT_AWAITING_APPROVAL)


def test_no_plan_pull_request_is_refused(context) -> None:
    context[0].plan_pull_request = None
    assert_refused(decide(context), ApprovalRefusal.NO_PLAN_PULL_REQUEST)


def test_no_planner_result_is_refused(context) -> None:
    context[0].comments[PLAN_PR] = []
    assert_refused(decide(context), ApprovalRefusal.NO_PLANNER_RESULT)


@pytest.mark.parametrize("status", ["needs-clarification", "blocked"])
def test_plan_not_ready_for_review_is_refused(context, status) -> None:
    context[0].comments[PLAN_PR] = [planner(status, "10:00")]
    assert_refused(decide(context), ApprovalRefusal.PLAN_NOT_READY_FOR_REVIEW)


def test_reader_refusal_gives_unknown_plan_status(context) -> None:
    context[0].comments[PLAN_PR] = [
        IssueComment(BOT, "2026-12-01T10:00:00Z", "## Planner result: ready-for-review\n\nMALFORMED\n")
    ]
    assert_refused(decide(context), ApprovalRefusal.PLAN_NOT_READY_FOR_REVIEW)


def test_reader_agent_disagreement_gives_unknown_plan_status(context) -> None:
    context[1].agent_override = "coder"
    assert_refused(decide(context), ApprovalRefusal.PLAN_NOT_READY_FOR_REVIEW)


def test_impostor_planner_results_are_never_read(context) -> None:
    context[0].comments[PLAN_PR] = [
        planner("ready-for-review", "10:00", "mallory"),
        planner("ready-for-review", "10:05", None),
    ]
    assert_refused(decide(context), ApprovalRefusal.NO_PLANNER_RESULT)
    assert context[1].reads == []


def test_newer_impostor_cannot_override_bot_plan(context) -> None:
    context[0].comments[PLAN_PR] = [
        planner("needs-clarification", "10:00"),
        planner("ready-for-review", "11:00", "mallory"),
    ]
    assert_refused(decide(context), ApprovalRefusal.PLAN_NOT_READY_FOR_REVIEW)


def test_close_bot_logins_are_impostors(context) -> None:
    context[0].comments[PLAN_PR] = [
        planner("ready-for-review", "10:00", "Forge[bot]"),
        planner("ready-for-review", "10:05", "forge[bot] "),
    ]
    assert_refused(decide(context), ApprovalRefusal.NO_PLANNER_RESULT)


def test_impostors_claim_cannot_bind_approval(context) -> None:
    context[0].comments[PLAN_PR] = [
        planner("ready-for-review", "10:00"),
        planner("ready-for-review", "11:00", "mallory", commit(OTHER_HEAD)),
    ]
    assert decide(context).is_honoured


def test_user_comment_that_looks_like_planner_is_ignored(context) -> None:
    context[0].comments[PLAN_PR] = [
        IssueComment("alice", "2026-12-01T10:00:00Z", "## Planner result: ready-for-review\n")
    ]
    assert_refused(decide(context), ApprovalRefusal.NO_PLANNER_RESULT)


def test_newest_trusted_planner_decides_regardless_of_list_order(context) -> None:
    context[0].comments[PLAN_PR] = [planner("ready-for-review", "11:00"), planner("needs-clarification", "10:00")]
    assert decide(context).is_honoured
    context[0].comments[PLAN_PR] = [planner("needs-clarification", "11:00"), planner("ready-for-review", "10:00")]
    assert_refused(decide(context), ApprovalRefusal.PLAN_NOT_READY_FOR_REVIEW)


def test_issue_and_plan_pr_comments_are_both_considered(context) -> None:
    context[0].comments[ISSUE] = [planner("needs-clarification", "12:00")]
    assert_refused(decide(context), ApprovalRefusal.PLAN_NOT_READY_FOR_REVIEW)


def test_equal_comment_times_choose_later_read_comment(context) -> None:
    context[0].comments[PLAN_PR] = [planner("ready-for-review", "10:00"), planner("blocked", "10:00")]
    assert_refused(decide(context), ApprovalRefusal.PLAN_NOT_READY_FOR_REVIEW)


def test_repeated_approval_gives_same_decision(context) -> None:
    assert decide(context) == decide(context)


@pytest.mark.parametrize("paths", [[], ["", "  "], None])
def test_missing_or_blank_declared_paths_are_refused(context, paths) -> None:
    context[1].plan = PlanSummary(paths, "2", "0")
    assert_refused(decide(context), ApprovalRefusal.NO_DECLARED_PATHS)


def test_infrastructure_tasks_refuse_approval(context) -> None:
    context[1].plan = PlanSummary(["src/"], "2", "1")
    assert_refused(decide(context), ApprovalRefusal.INFRASTRUCTURE_TASKS)


@pytest.mark.parametrize("app_tasks", ["0", "", "many"])
def test_no_application_tasks_honours_as_block(context, app_tasks) -> None:
    context[1].plan = PlanSummary(["src/"], app_tasks, "0")
    outcome = decide(context)
    assert outcome.is_honoured
    assert outcome.next == Transition.block(Reason.NO_APPLICATION_TASKS)


def test_sensitive_plan_with_write_role_is_refused_with_paths(context) -> None:
    context[1].plan = PlanSummary(["infra/main.tf", "src/app/"], "1", "0")
    context[0].changed_files = ["src/app/a.cs"]
    outcome = decide(context, ApprovalPolicy(None, "infra/"))
    assert_refused(outcome, ApprovalRefusal.SENSITIVE_NEEDS_ADMIN_OR_MAINTAIN)
    assert outcome.policy is not None and outcome.policy.sensitive_paths == ("infra/main.tf",)


def test_sensitive_changed_file_is_considered(context) -> None:
    context[0].changed_files = ["INFRA/x.tf"]
    assert_refused(decide(context, ApprovalPolicy(None, "infra/")), ApprovalRefusal.SENSITIVE_NEEDS_ADMIN_OR_MAINTAIN)


@pytest.mark.parametrize("role", ["admin", "maintain"])
def test_sensitive_plan_honoured_for_admin_or_maintain(context, role) -> None:
    context[0].changed_files = ["infra/x.tf"]
    context[0].roles[APPROVER] = role
    assert decide(context, ApprovalPolicy(None, "infra/")).is_honoured


def test_unknown_role_fails_closed_for_sensitive_plan(context) -> None:
    context[0].changed_files = ["infra/x.tf"]
    assert_refused(decide(context, ApprovalPolicy(None, "infra/")), ApprovalRefusal.SENSITIVE_NEEDS_ADMIN_OR_MAINTAIN)


def test_unreadable_changed_files_fail_closed_when_sensitive_configured(context) -> None:
    context[0].changed_files = None
    assert_refused(decide(context, ApprovalPolicy(None, "infra/")), ApprovalRefusal.PLAN_PATHS_UNREADABLE)


def test_without_sensitive_paths_does_not_read_changed_files_or_role(context) -> None:
    assert decide(context).is_honoured
    assert "get_changed_files" not in context[0].calls
    assert "get_role_name" not in context[0].calls


def test_plan_commit_equal_to_head_is_honoured(context) -> None:
    context[0].comments[PLAN_PR] = [planner("ready-for-review", "10:00", commit_line=commit(HEAD))]
    assert decide(context).is_honoured


def test_plan_commit_comparison_ignores_hex_case(context) -> None:
    context[0].comments[PLAN_PR] = [planner("ready-for-review", "10:00", commit_line=commit(HEAD.upper()))]
    assert decide(context).is_honoured


def test_different_head_refuses_approval(context) -> None:
    context[0].comments[PLAN_PR] = [planner("ready-for-review", "10:00", commit_line=commit(OTHER_HEAD))]
    outcome = decide(context)
    assert outcome.verdict is ApprovalVerdict.REFUSED
    assert outcome.binding is PlanBindingRefusal.PLAN_COMMIT_MISMATCH
    assert outcome.policy is not None and outcome.policy.is_approved
    assert outcome.removes_ready_for_dev and outcome.next is None


def test_unknown_head_fails_closed_with_claim(context) -> None:
    context[0].plan_pull_request = PullRequestInfo(PLAN_PR, "")
    context[0].comments[PLAN_PR] = [planner("ready-for-review", "10:00", commit_line=commit(HEAD))]
    assert decide(context).binding is PlanBindingRefusal.PLAN_COMMIT_MISMATCH


@pytest.mark.parametrize(
    "line",
    [
        "Plan commit: 0123456789abcdef",
        "Plan commit: zzzz456789abcdef0123456789abcdef01234567",
        f"Plan commit:  {HEAD}",
        f"Plan commit: {HEAD} and more",
        "Plan commit:",
    ],
)
def test_malformed_plan_commit_is_refused(context, line) -> None:
    context[0].comments[PLAN_PR] = [planner("ready-for-review", "10:00", commit_line=line)]
    outcome = decide(context)
    assert outcome.verdict is ApprovalVerdict.REFUSED
    assert outcome.binding is PlanBindingRefusal.PLAN_COMMIT_MALFORMED


def test_plan_without_claim_remains_compatible(context) -> None:
    context[0].comments[PLAN_PR] = [planner("ready-for-review", "10:00")]
    context[0].plan_pull_request = PullRequestInfo(PLAN_PR, OTHER_HEAD)
    assert decide(context).is_honoured


def test_claim_inside_agent_body_is_ignored(context) -> None:
    body = f"## Planner result: ready-for-review\n\n```json\n{{}}\n```\n\nSome text.\n{commit(OTHER_HEAD)}\n"
    context[0].comments[PLAN_PR] = [IssueComment(BOT, "2026-12-01T10:00:00Z", body)]
    assert decide(context).is_honoured


def test_only_first_nonblank_line_under_heading_is_claim(context) -> None:
    body = f"## Planner result: ready-for-review\n\n{commit(HEAD)}\n{commit(OTHER_HEAD)}\n\n```json\n{{}}\n```\n"
    context[0].comments[PLAN_PR] = [IssueComment(BOT, "2026-12-01T10:00:00Z", body)]
    assert decide(context).is_honoured


def test_binding_follows_newest_trusted_result(context) -> None:
    context[0].comments[PLAN_PR] = [
        planner("ready-for-review", "10:00", commit_line=commit(OTHER_HEAD)),
        planner("ready-for-review", "11:00", commit_line=commit(HEAD)),
    ]
    assert decide(context).is_honoured
    context[0].comments[PLAN_PR] = [
        planner("ready-for-review", "10:00", commit_line=commit(HEAD)),
        planner("ready-for-review", "11:00", commit_line=commit(OTHER_HEAD)),
    ]
    assert decide(context).binding is PlanBindingRefusal.PLAN_COMMIT_MISMATCH


def test_policy_refusal_keeps_reason_when_binding_also_fails(context) -> None:
    context[1].plan = PlanSummary([], "1", "0")
    context[0].comments[PLAN_PR] = [planner("ready-for-review", "10:00", commit_line=commit(OTHER_HEAD))]
    assert_refused(decide(context), ApprovalRefusal.NO_DECLARED_PATHS)


def test_binding_also_refuses_approval_that_would_block_for_no_app_tasks(context) -> None:
    context[1].plan = PlanSummary(["src/"], "0", "0")
    context[0].comments[PLAN_PR] = [planner("ready-for-review", "10:00", commit_line=commit(OTHER_HEAD))]
    assert decide(context).binding is PlanBindingRefusal.PLAN_COMMIT_MISMATCH


def test_use_case_has_no_writer_port() -> None:
    import inspect

    assert "github_writer" not in str(inspect.signature(DecideApproval))


def test_port_exception_propagates_unchanged(context) -> None:
    class RaisingReader(FakeGitHubReader):
        def get_writer(self, repository: str, login: str) -> WriterFacts:
            error = RuntimeError("reader stopped")
            raise error

    github, reader = context
    with pytest.raises(RuntimeError, match="reader stopped"):
        DecideApproval(RaisingReader(), reader, ApprovalPolicy(None, None), BOT).execute(REQUEST, APPROVER)


@pytest.mark.parametrize("dependency", ["github", "results", "policy", "bot_login"])
def test_constructor_rejects_null_dependency(context, dependency: str) -> None:
    github, reader = context
    values = {"github": github, "results": reader, "policy": ApprovalPolicy(None, None), "bot_login": BOT}
    values[dependency] = None
    with pytest.raises(TypeError):
        DecideApproval(values["github"], values["results"], values["policy"], values["bot_login"])


@pytest.mark.parametrize("request_arg,approver", [(None, APPROVER), (REQUEST, None)])
def test_execute_rejects_null_request_or_approver(context, request_arg, approver) -> None:
    with pytest.raises(TypeError):
        DecideApproval(context[0], context[1], ApprovalPolicy(None, None), BOT).execute(request_arg, approver)
