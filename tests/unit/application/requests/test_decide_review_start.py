"""Translations of DecideReviewStartTests.cs (all facts and theory cases)."""

import pytest
from fakes.fake_github_reader import FakeGitHubReader
from fakes.fake_plan_branch_history import FakePlanBranchHistory
from fakes.fake_result_reader import FakeResultReader

from agentic_forge.application.ports.issue_comment import IssueComment
from agentic_forge.application.ports.plan_branch_relation import PlanBranchRelation
from agentic_forge.application.ports.plan_summary import PlanSummary
from agentic_forge.application.ports.pull_request_info import PullRequestInfo
from agentic_forge.application.ports.request_ref import RequestRef
from agentic_forge.application.requests.decide_review_start import DecideReviewStart
from agentic_forge.application.requests.plan_binding_refusal import PlanBindingRefusal
from agentic_forge.application.requests.review_start_verdict import ReviewStartVerdict
from agentic_forge.domain.paths.sensitive_paths import SensitivePaths
from agentic_forge.domain.workflow.reason import Reason
from agentic_forge.domain.workflow.result_thread import ResultThread
from agentic_forge.domain.workflow.stage import Stage
from agentic_forge.domain.workflow.state_effect import StateEffect
from agentic_forge.domain.workflow.transition import Transition

BOT = "forge[bot]"
ISSUE = 12
PLAN_PR = 7
HEAD = "0123456789abcdef0123456789abcdef01234567"
OTHER_HEAD = "fedcba9876543210fedcba9876543210fedcba98"
REQUEST = RequestRef("o/r", ISSUE)


def planner(time: str, author: str | None = BOT, commit_line: str | None = None) -> IssueComment:
    claim = "" if commit_line is None else f"\n{commit_line}\n"
    return IssueComment(
        author, f"2026-12-01T{time}:00Z", f"## Planner result: ready-for-review\n{claim}\n```json\n{{}}\n```\n"
    )


def commit(sha: str) -> str:
    return f"Plan commit: {sha}"


def context() -> tuple[FakeGitHubReader, FakeResultReader, FakePlanBranchHistory]:
    github = FakeGitHubReader()
    github.plan_pull_request = PullRequestInfo(PLAN_PR, HEAD)
    github.changed_files = ["src/app/a.cs"]
    github.comments[PLAN_PR] = [planner("10:00")]
    return github, FakeResultReader(), FakePlanBranchHistory()


def decide(ctx, sensitive: str | None = None):
    github, reader, history = ctx
    return DecideReviewStart(github, reader, history, SensitivePaths(sensitive), BOT).execute(REQUEST)


def assert_blocked(outcome, reason: Reason) -> None:
    assert outcome.verdict is ReviewStartVerdict.BLOCKED
    assert not outcome.is_allowed
    assert outcome.reason is reason
    assert outcome.next == Transition.block(reason)
    assert outcome.binding is None


def test_changes_inside_approved_paths_allow_reviewer_on_plan_pr() -> None:
    outcome = decide(context())
    assert outcome.is_allowed
    assert outcome.next == Transition.send(Stage.REVIEWER, ResultThread.PLAN_PULL_REQUEST, StateEffect.keep())
    assert outcome.files == ()
    assert outcome.binding is None


def test_request_folder_is_always_in_scope() -> None:
    ctx = context()
    ctx[0].changed_files = ["src/app/a.cs", ".forge/requests/12/notes.md"]
    assert decide(ctx).is_allowed


def test_out_of_scope_files_are_reported_in_order() -> None:
    ctx = context()
    ctx[0].changed_files = ["src/app/a.cs", "docs/x.md", "src/application/b.cs"]
    outcome = decide(ctx)
    assert_blocked(outcome, Reason.OUT_OF_SCOPE)
    assert outcome.files == ("docs/x.md", "src/application/b.cs")


def test_other_request_folder_and_traversal_are_out_of_scope() -> None:
    ctx = context()
    ctx[0].changed_files = [".forge/requests/13/n.md", "src/app/../../etc/x"]
    outcome = decide(ctx)
    assert_blocked(outcome, Reason.OUT_OF_SCOPE)
    assert len(outcome.files) == 2


def test_sensitive_file_not_declared_blocks_even_inside_wider_path() -> None:
    ctx = context()
    ctx[1].plan = PlanSummary(["src/"], "1", "0")
    ctx[0].changed_files = ["src/app/a.cs", "src/auth/login.cs"]
    outcome = decide(ctx, "src/auth")
    assert_blocked(outcome, Reason.UNAPPROVED_SENSITIVE)
    assert outcome.files == ("src/auth/login.cs",)


def test_declared_sensitive_path_allows_file() -> None:
    ctx = context()
    ctx[1].plan = PlanSummary(["src/", "src/auth/"], "1", "0")
    ctx[0].changed_files = ["src/auth/login.cs"]
    assert decide(ctx, "src/auth").is_allowed


def test_no_sensitive_paths_allows_sensitive_looking_file() -> None:
    ctx = context()
    ctx[1].plan = PlanSummary(["src/"], "1", "0")
    ctx[0].changed_files = ["src/auth/login.cs"]
    assert decide(ctx).is_allowed


def test_missing_plan_pr_blocks_without_reads() -> None:
    ctx = context()
    ctx[0].plan_pull_request = None
    outcome = decide(ctx)
    assert_blocked(outcome, Reason.NO_PLAN_PULL_REQUEST_FOR_REVIEW)
    assert outcome.gate is None and outcome.facts is None
    assert ctx[0].calls == [] and ctx[1].reads == []
    assert outcome.files == ()


def test_unreadable_changed_files_block() -> None:
    ctx = context()
    ctx[0].changed_files = None
    assert_blocked(decide(ctx), Reason.FILES_UNREADABLE)


def test_missing_planner_result_blocks_as_unreadable_plan() -> None:
    ctx = context()
    ctx[0].comments[PLAN_PR] = []
    assert_blocked(decide(ctx), Reason.PLAN_UNREADABLE)


def test_reader_refusal_blocks_as_unreadable_plan() -> None:
    ctx = context()
    ctx[0].comments[PLAN_PR] = [
        IssueComment(BOT, "2026-12-01T10:00:00Z", "## Planner result: ready-for-review\nMALFORMED")
    ]
    assert_blocked(decide(ctx), Reason.PLAN_UNREADABLE)


def test_reader_agent_disagreement_blocks_as_unreadable_plan() -> None:
    ctx = context()
    ctx[1].agent_override = "coder"
    assert_blocked(decide(ctx), Reason.PLAN_UNREADABLE)


def test_unreadable_plan_paths_block() -> None:
    ctx = context()
    ctx[1].plan = PlanSummary(None, "1", "0")
    assert_blocked(decide(ctx), Reason.PLAN_UNREADABLE)


def test_empty_plan_paths_leave_every_file_out_of_scope() -> None:
    ctx = context()
    ctx[1].plan = PlanSummary([], "1", "0")
    assert_blocked(decide(ctx), Reason.OUT_OF_SCOPE)


def test_unreadable_files_are_reported_before_unreadable_plan() -> None:
    ctx = context()
    ctx[0].changed_files = None
    ctx[0].comments[PLAN_PR] = []
    assert_blocked(decide(ctx), Reason.FILES_UNREADABLE)


def test_impostor_planner_is_never_read_and_bot_result_stands() -> None:
    ctx = context()
    impostor = planner("11:00", "mallory", "Impostor line")
    ctx[1].plans_by_body[impostor.body] = PlanSummary(["docs/"], "1", "0")
    bot_result = planner("10:00")
    ctx[0].comments[PLAN_PR] = [bot_result, impostor]
    assert decide(ctx).is_allowed
    assert ctx[1].reads == [bot_result.body]


def test_only_impostor_planner_means_no_plan() -> None:
    ctx = context()
    ctx[0].comments[PLAN_PR] = [planner("10:00", "mallory")]
    assert_blocked(decide(ctx), Reason.PLAN_UNREADABLE)
    assert ctx[1].reads == []


def test_issue_planner_result_counts_and_newest_wins() -> None:
    ctx = context()
    newer = planner("11:00")
    ctx[0].comments[ISSUE] = [newer]
    ctx[0].comments[PLAN_PR] = [planner("10:00")]
    ctx[1].plans_by_body[newer.body] = PlanSummary(["docs/"], "1", "0")
    assert_blocked(decide(ctx), Reason.OUT_OF_SCOPE)


def test_matching_plan_commit_is_allowed_without_case() -> None:
    ctx = context()
    ctx[0].comments[PLAN_PR] = [planner("10:00", commit_line=commit(HEAD.upper()))]
    assert decide(ctx).is_allowed


def test_head_equal_to_plan_commit_never_reads_history() -> None:
    ctx = context()
    ctx[0].comments[PLAN_PR] = [planner("10:00", commit_line=commit(HEAD))]
    assert decide(ctx).is_allowed
    assert ctx[2].queries == []


def test_engine_only_descendant_is_allowed() -> None:
    ctx = context()
    ctx[0].comments[PLAN_PR] = [planner("10:00", commit_line=commit(OTHER_HEAD))]
    ctx[2].relation = PlanBranchRelation(True, True)
    outcome = decide(ctx)
    assert outcome.is_allowed
    assert ctx[2].queries == [("o/r", OTHER_HEAD, HEAD)]


def test_commit_by_other_identity_refuses_review() -> None:
    ctx = context()
    ctx[0].comments[PLAN_PR] = [planner("10:00", commit_line=commit(OTHER_HEAD))]
    ctx[2].relation = PlanBranchRelation(True, False)
    outcome = decide(ctx)
    assert not outcome.is_allowed
    assert outcome.binding is PlanBindingRefusal.COMMITS_BY_OTHERS
    assert outcome.next is None


def test_non_ancestor_refuses_review_before_engine_flag() -> None:
    ctx = context()
    ctx[0].comments[PLAN_PR] = [planner("10:00", commit_line=commit(OTHER_HEAD))]
    ctx[2].relation = PlanBranchRelation(False, True)
    assert decide(ctx).binding is PlanBindingRefusal.NOT_DESCENDANT


def test_unreadable_history_refuses_review() -> None:
    ctx = context()
    ctx[0].comments[PLAN_PR] = [planner("10:00", commit_line=commit(OTHER_HEAD))]
    assert decide(ctx).binding is PlanBindingRefusal.HISTORY_UNREADABLE


def test_malformed_plan_commit_refuses_without_history_read() -> None:
    ctx = context()
    ctx[0].comments[PLAN_PR] = [planner("10:00", commit_line="Plan commit: abc")]
    assert decide(ctx).binding is PlanBindingRefusal.PLAN_COMMIT_MALFORMED
    assert ctx[2].queries == []


def test_impostor_claim_is_not_a_claim() -> None:
    ctx = context()
    ctx[0].comments[PLAN_PR] = [planner("10:00"), planner("11:00", "mallory", commit(OTHER_HEAD))]
    assert decide(ctx).is_allowed
    assert ctx[2].queries == []


def test_gate_block_keeps_reason_and_skips_binding() -> None:
    ctx = context()
    ctx[0].comments[PLAN_PR] = [planner("10:00", commit_line=commit(OTHER_HEAD))]
    ctx[0].changed_files = ["docs/x.md"]
    ctx[2].relation = PlanBranchRelation(False, False)
    assert_blocked(decide(ctx), Reason.OUT_OF_SCOPE)
    assert ctx[2].queries == []


def test_absent_claim_is_compatible_and_skips_history() -> None:
    ctx = context()
    ctx[2].relation = None
    assert decide(ctx).is_allowed
    assert ctx[2].queries == []


def test_repeated_decision_is_same() -> None:
    ctx = context()
    first, second = decide(ctx), decide(ctx)
    assert (first.verdict, first.next, first.files, first.binding) == (
        second.verdict,
        second.next,
        second.files,
        second.binding,
    )


def test_only_changed_files_port_is_recorded_and_no_writer_lookup() -> None:
    ctx = context()
    decide(ctx)
    assert set(ctx[0].calls) == {"get_changed_files"}


def test_empty_head_with_claim_queries_history_with_empty_head() -> None:
    ctx = context()
    ctx[0].plan_pull_request = PullRequestInfo(PLAN_PR, "")
    ctx[0].comments[PLAN_PR] = [planner("10:00", commit_line=commit(OTHER_HEAD))]
    decide(ctx)
    assert ctx[2].queries == [("o/r", OTHER_HEAD, "")]


def test_claim_sha_case_is_preserved_in_history_query() -> None:
    ctx = context()
    sha = OTHER_HEAD.upper()
    ctx[0].comments[PLAN_PR] = [planner("10:00", commit_line=commit(sha))]
    decide(ctx)
    assert ctx[2].queries == [("o/r", sha, HEAD)]


def test_review_binding_never_returns_approval_only_mismatch() -> None:
    assert PlanBindingRefusal.PLAN_COMMIT_MISMATCH.name == "PLAN_COMMIT_MISMATCH"
    ctx = context()
    ctx[0].comments[PLAN_PR] = [planner("10:00", commit_line=commit(OTHER_HEAD))]
    ctx[2].relation = PlanBranchRelation(False, False)
    assert decide(ctx).binding is PlanBindingRefusal.NOT_DESCENDANT


def test_review_facts_issue_is_request_folder_number() -> None:
    assert decide(context()).facts is not None and decide(context()).facts.issue == "12"


def test_review_has_no_writer_port() -> None:
    import inspect

    assert "github_writer" not in str(inspect.signature(DecideReviewStart))


def test_port_exception_propagates_unchanged() -> None:
    class RaisingReader(FakeGitHubReader):
        def find_open_plan_pull_request(self, request: RequestRef) -> PullRequestInfo | None:
            raise LookupError("lookup stopped")

    ctx = context()
    with pytest.raises(LookupError, match="lookup stopped"):
        DecideReviewStart(RaisingReader(), ctx[1], ctx[2], SensitivePaths(None), BOT).execute(REQUEST)


@pytest.mark.parametrize("dependency", ["github", "results", "history", "sensitive", "bot_login"])
def test_constructor_rejects_null_dependency(dependency: str) -> None:
    ctx = context()
    values = {
        "github": ctx[0],
        "results": ctx[1],
        "history": ctx[2],
        "sensitive": SensitivePaths(None),
        "bot_login": BOT,
    }
    values[dependency] = None
    with pytest.raises(TypeError):
        DecideReviewStart(
            values["github"], values["results"], values["history"], values["sensitive"], values["bot_login"]
        )


def test_execute_rejects_null_request() -> None:
    ctx = context()
    with pytest.raises(TypeError):
        DecideReviewStart(ctx[0], ctx[1], ctx[2], SensitivePaths(None), BOT).execute(None)
