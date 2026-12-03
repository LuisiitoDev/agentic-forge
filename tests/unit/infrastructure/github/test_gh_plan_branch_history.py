"""Translated cases from GhPlanBranchHistoryTests.cs."""

import pytest

from agentic_forge.application.ports.plan_branch_relation import PlanBranchRelation
from agentic_forge.infrastructure.github.gh_plan_branch_history import ENGINE_EMAIL, GhPlanBranchHistory

from .fakes.fake_gh_runner import FakeGhRunner

PLAN, HEAD = "a" * 40, "b" * 40


def commit(author: object, committer: object, sha: str = "c" * 40) -> str:
    import json

    return json.dumps({"sha": sha, "author": author, "committer": committer})


def page(status: str, ahead: int, total: int, base: str | None, *commits: str) -> str:
    import json

    return json.dumps(
        {
            "status": status,
            "ahead_by": ahead,
            "total_commits": total,
            "merge_base": base,
            "commits": [json.loads(item) for item in commits],
        }
    )


def run(output: str, repo: str = "octo/target", plan: str = PLAN, head: str = HEAD) -> PlanBranchRelation | None:
    return GhPlanBranchHistory(FakeGhRunner.returning(output)).get_relation(repo, plan, head)


def test_identical_empty_and_call_projection() -> None:
    runner = FakeGhRunner.returning(page("identical", 0, 0, PLAN))
    assert GhPlanBranchHistory(runner).get_relation("octo/target", PLAN, HEAD).only_engine_commits_since  # type: ignore[union-attr]
    assert runner.calls[0][:4] == (
        "api",
        f"repos/octo/target/compare/{PLAN}...{HEAD}?per_page=100",
        "--paginate",
        "--jq",
    )
    assert (
        runner.calls[0][4]
        == "{status: .status, ahead_by: .ahead_by, total_commits: .total_commits, merge_base: .merge_base_commit.sha, commits: [.commits[] | {sha: .sha, author: .commit.author.email, committer: .commit.committer.email}]}"  # noqa: E501 (verbatim C# literal)
    )


def test_ahead_engine_only_and_foreign() -> None:
    output = page("ahead", 2, 2, PLAN, commit(ENGINE_EMAIL, ENGINE_EMAIL), commit(ENGINE_EMAIL, ENGINE_EMAIL, "d" * 40))
    assert (
        GhPlanBranchHistory(FakeGhRunner.returning(output))
        .get_relation("octo/target", PLAN, HEAD)
        .only_engine_commits_since
    )  # type: ignore[union-attr]
    output = page(
        "ahead",
        2,
        2,
        PLAN,
        commit(ENGINE_EMAIL, ENGINE_EMAIL),
        commit("someone@example.com", "someone@example.com", "d" * 40),
    )
    assert (
        not GhPlanBranchHistory(FakeGhRunner.returning(output))
        .get_relation("octo/target", PLAN, HEAD)
        .only_engine_commits_since
    )  # type: ignore[union-attr]


@pytest.mark.parametrize(
    "author,committer",
    [
        (ENGINE_EMAIL, "someone@example.com"),
        ("someone@example.com", ENGINE_EMAIL),
        ("Forge-Agent@users.noreply.github.com", ENGINE_EMAIL),
        (" " + ENGINE_EMAIL, ENGINE_EMAIL),
        (ENGINE_EMAIL, None),
        (5, ENGINE_EMAIL),
        (None, ENGINE_EMAIL),
    ],
)
def test_non_engine_commit_identity(author: object, committer: object) -> None:
    output = page("ahead", 1, 1, PLAN, commit(author, committer))
    relation = GhPlanBranchHistory(FakeGhRunner.returning(output)).get_relation("octo/target", PLAN, HEAD)
    assert relation is not None and relation.plan_commit_is_ancestor and not relation.only_engine_commits_since


@pytest.mark.parametrize("status", ["diverged", "behind"])
def test_diverged_and_behind_are_not_ancestor(status: str) -> None:
    relation = run(page(status, 1, 1, "e" * 40, commit(ENGINE_EMAIL, ENGINE_EMAIL)))
    assert relation is not None and not relation.plan_commit_is_ancestor and not relation.only_engine_commits_since


def test_other_merge_base_is_unreadable() -> None:
    assert run(page("ahead", 1, 1, "e" * 40, commit(ENGINE_EMAIL, ENGINE_EMAIL))) is None


def test_pages_merge_and_later_foreign_commit_seen() -> None:
    output = (
        page("ahead", 2, 2, PLAN, commit(ENGINE_EMAIL, ENGINE_EMAIL))
        + "\n"
        + page("ahead", 2, 2, PLAN, commit("x@y.z", "x@y.z", "d" * 40))
    )
    relation = run(output)
    assert relation is not None and not relation.only_engine_commits_since


def test_truncated_or_disagreeing_pages_rejected() -> None:
    assert run(page("ahead", 300, 300, PLAN, commit(ENGINE_EMAIL, ENGINE_EMAIL))) is None
    output = (
        page("ahead", 2, 2, PLAN, commit(ENGINE_EMAIL, ENGINE_EMAIL))
        + "\n"
        + page("ahead", 3, 3, PLAN, commit(ENGINE_EMAIL, ENGINE_EMAIL, "d" * 40))
    )
    assert run(output) is None


@pytest.mark.parametrize(
    "output",
    [
        "",
        "not json",
        "[]",
        '{"status":"ahead"}',
        '{"status":"weird","ahead_by":0,"total_commits":0,"merge_base":null,"commits":[]}',
        '{"status":"ahead","ahead_by":1,"total_commits":1,"merge_base":null,"commits":[5]}',
        '{"status":"ahead","ahead_by":1,"total_commits":1,"merge_base":null,"commits":{}}',
    ],
)
def test_malformed_output(output: str) -> None:
    assert run(output) is None


def test_failure_startup_cancellation_and_bad_inputs() -> None:
    assert GhPlanBranchHistory(FakeGhRunner.failing()).get_relation("octo/target", PLAN, HEAD) is None
    assert (
        GhPlanBranchHistory(FakeGhRunner(lambda _: (_ for _ in ()).throw(RuntimeError("no gh")))).get_relation(
            "octo/target", PLAN, HEAD
        )
        is None
    )
    with pytest.raises(InterruptedError):
        GhPlanBranchHistory(FakeGhRunner(lambda _: (_ for _ in ()).throw(InterruptedError()))).get_relation(
            "octo/target", PLAN, HEAD
        )
    for repo, plan_sha, head_sha in [
        ("octo", PLAN, HEAD),
        ("octo/../x", PLAN, HEAD),
        ("octo/target?x=1", PLAN, HEAD),
        ("octo/target", "abc", HEAD),
        ("octo/target", "A" * 40, HEAD),
        ("octo/target", "a" * 64, HEAD),
        ("octo/target", PLAN, "abc"),
    ]:
        runner = FakeGhRunner.returning(page("identical", 0, 0, PLAN))
        assert GhPlanBranchHistory(runner).get_relation(repo, plan_sha, head_sha) is None
        assert runner.calls == []


def test_null_repository_never_calls_gh() -> None:
    runner = FakeGhRunner.returning(page("identical", 0, 0, PLAN))
    assert GhPlanBranchHistory(runner).get_relation(None, PLAN, HEAD) is None  # type: ignore[arg-type]
    assert runner.calls == []
