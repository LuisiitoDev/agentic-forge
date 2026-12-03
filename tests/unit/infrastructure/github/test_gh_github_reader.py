"""Translated cases from GhGitHubReaderTests.cs."""

import pytest

from agentic_forge.application.ports.request_ref import RequestRef
from agentic_forge.infrastructure.github.gh_github_reader import GhGitHubReader
from agentic_forge.infrastructure.github.gh_result import GhResult

from .fakes.fake_gh_runner import FakeGhRunner

REQ = RequestRef("octo/target", 7)
SHA = "0123456789abcdef0123456789abcdef01234567"


def test_labels_json_lines_and_exact_argv() -> None:
    runner = FakeGhRunner.returning('"forge"\n"needs: \\"x\\"\\nnew"\n"--help"\n')
    labels = GhGitHubReader(runner).get_labels(REQ)
    assert labels == {"forge", 'needs: "x"\nnew', "--help"}
    assert runner.calls == [
        ("api", "repos/octo/target/issues/7/labels", "--paginate", "--jq", ".[ ].name | @json".replace("[ ]", "[]"))
    ]


@pytest.mark.parametrize("output", ["not json", "12", '"a"\n{'])
def test_labels_malformed(output: str) -> None:
    assert not GhGitHubReader(FakeGhRunner.returning(output)).get_labels(REQ)


def test_labels_failure_and_requester() -> None:
    assert not GhGitHubReader(FakeGhRunner.failing()).get_labels(REQ)
    runner = FakeGhRunner.returning("octocat\n")
    assert GhGitHubReader(runner).get_requester(REQ) == "octocat"
    assert runner.calls == [("api", "repos/octo/target/issues/7", "--jq", ".user.login")]


@pytest.mark.parametrize("output", ["", "a/b", "a b", "a\nb", "../x"])
def test_requester_rejects_odd_logins(output: str) -> None:
    assert GhGitHubReader(FakeGhRunner.returning(output)).get_requester(REQ) == ""
    assert GhGitHubReader(FakeGhRunner.failing()).get_requester(REQ) == ""


def test_requester_bot_login() -> None:
    assert GhGitHubReader(FakeGhRunner.returning("forge-app[bot]")).get_requester(REQ) == "forge-app[bot]"


def test_comments_order_and_missing_author() -> None:
    output = '{"body":"hi","created_at":"2026-01-01T00:00:00Z","user":{"login":"forge[bot]"}}\n{"body":null,"created_at":"2026-01-02T00:00:00Z","user":null}'  # noqa: E501 (verbatim C# literal)
    runner = FakeGhRunner.returning(output)
    comments = GhGitHubReader(runner).get_comments("octo/target", 9)
    assert [(c.author, c.created_at, c.body) for c in comments] == [
        ("forge[bot]", "2026-01-01T00:00:00Z", "hi"),
        (None, "2026-01-02T00:00:00Z", ""),
    ]
    assert runner.calls == [("api", "repos/octo/target/issues/9/comments", "--paginate", "--jq", ".[]")]


@pytest.mark.parametrize("output", ['{"body":"x"}', '{"body":"x","created_at":5}', '{"body":'])
def test_comments_malformed(output: str) -> None:
    assert GhGitHubReader(FakeGhRunner.returning(output)).get_comments("octo/target", 9) == []


def test_comments_failure_and_invalid_repository() -> None:
    assert GhGitHubReader(FakeGhRunner.failing()).get_comments("octo/target", 9) == []
    runner = FakeGhRunner.returning("{}")
    assert GhGitHubReader(runner).get_comments("octo/target/../x", 9) == []
    assert runner.calls == []


def test_plan_pull_request_and_argv() -> None:
    runner = FakeGhRunner.returning(f'{{"number":12,"sha":"{SHA}"}}\n')
    assert GhGitHubReader(runner).find_open_plan_pull_request(REQ).head_sha == SHA  # type: ignore[union-attr]
    assert runner.calls[0][1] == "repos/octo/target/pulls?head=octo:forge/issue-7&state=open"


@pytest.mark.parametrize(
    "output",
    [
        "",
        "\n",
        "nope",
        '{"number":0,"sha":"' + SHA + '"}',
        '{"number":3,"sha":"xyz"}',
        '{"number":3,"sha":null}',
        '{"number":"3","sha":"' + SHA + '"}',
        "[1]",
    ],
)
def test_plan_pull_request_malformed(output: str) -> None:
    assert GhGitHubReader(FakeGhRunner.returning(output)).find_open_plan_pull_request(REQ) is None


def test_changed_files_keep_odd_paths() -> None:
    runner = FakeGhRunner.returning('"src/a.cs"\n"docs/with\\nnewline.md"\n"../../etc/passwd"\n')
    assert GhGitHubReader(runner).get_changed_files("octo/target", 4) == [
        "src/a.cs",
        "docs/with\nnewline.md",
        "../../etc/passwd",
    ]
    assert runner.calls[0][1] == "repos/octo/target/pulls/4/files"


def test_changed_files_empty_and_unknown() -> None:
    assert GhGitHubReader(FakeGhRunner.returning("")).get_changed_files("octo/target", 4) == []
    assert GhGitHubReader(FakeGhRunner.failing()).get_changed_files("octo/target", 4) is None
    assert GhGitHubReader(FakeGhRunner.returning('"a"\n3')).get_changed_files("octo/target", 4) is None


def test_writer_facts_calls_in_order() -> None:
    runner = FakeGhRunner(lambda a: GhResult(0, "User\n" if a[1].startswith("users/") else "write\n", ""))
    facts = GhGitHubReader(runner).get_writer("octo/target", "octocat")
    assert (facts.login, facts.account_type, facts.permission) == ("octocat", "User", "write")
    assert runner.calls == [
        ("api", "users/octocat", "--jq", ".type"),
        ("api", "repos/octo/target/collaborators/octocat/permission", "--jq", ".permission"),
    ]


def test_writer_facts_failures_and_invalid_login() -> None:
    facts = GhGitHubReader(FakeGhRunner.failing()).get_writer("octo/target", "octocat")
    assert facts.account_type is None and facts.permission is None
    runner = FakeGhRunner.returning("write")
    assert GhGitHubReader(runner).get_writer("octo/target", "a?b").account_type is None
    assert GhGitHubReader(runner).get_role_name("octo/target", "a?b") == ""
    assert runner.calls == []


def test_role_name_sanitization() -> None:
    assert GhGitHubReader(FakeGhRunner.returning("maintain\n")).get_role_name("octo/target", "octocat") == "maintain"
    assert GhGitHubReader(FakeGhRunner.failing()).get_role_name("octo/target", "octocat") == ""
    assert GhGitHubReader(FakeGhRunner.returning("a\x00b")).get_role_name("octo/target", "octocat") == ""


def test_start_failure_and_cancellation() -> None:
    runner = FakeGhRunner(lambda _: (_ for _ in ()).throw(RuntimeError("cannot start")))
    assert not GhGitHubReader(runner).get_labels(REQ)
    cancelled = FakeGhRunner(lambda _: (_ for _ in ()).throw(InterruptedError()))
    with pytest.raises(InterruptedError):
        GhGitHubReader(cancelled).get_labels(REQ)


def test_failed_plan_lookup_is_none() -> None:
    assert GhGitHubReader(FakeGhRunner.failing()).find_open_plan_pull_request(REQ) is None


def test_invalid_request_inputs_do_not_call_gh() -> None:
    runner = FakeGhRunner.returning('"x"')
    reader = GhGitHubReader(runner)
    assert reader.get_labels(RequestRef("octo/target?x=1", 7)) == set()
    assert reader.get_labels(RequestRef("octo/target", 0)) == set()
    assert reader.find_open_plan_pull_request(RequestRef("nope", 1)) is None
    assert runner.calls == []
