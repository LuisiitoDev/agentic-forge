"""Translated cases from GhGitHubWriterTests.cs."""

import pytest

from agentic_forge.application.ports.request_ref import RequestRef
from agentic_forge.infrastructure.github.gh_failed_error import GhFailedError
from agentic_forge.infrastructure.github.gh_github_writer import GhGitHubWriter
from agentic_forge.infrastructure.github.gh_result import GhResult

from .fakes.fake_gh_runner import FakeGhRunner

REQUEST = RequestRef("octo/target", 7)


def test_add_label_as_single_field_argument() -> None:
    runner = FakeGhRunner.returning("[]")
    GhGitHubWriter(runner).add_label(REQUEST, "state: x; $(rm -rf /)")
    assert runner.calls == [
        ("api", "-X", "POST", "repos/octo/target/issues/7/labels", "-f", "labels[]=state: x; $(rm -rf /)")
    ]


def test_remove_label_escapes_path() -> None:
    runner = FakeGhRunner.returning("")
    GhGitHubWriter(runner).remove_label(REQUEST, "a/b c?d")
    assert runner.calls == [("api", "-X", "DELETE", "repos/octo/target/issues/7/labels/a%2Fb%20c%3Fd")]


def test_absent_label_remove_is_not_error() -> None:
    GhGitHubWriter(FakeGhRunner.failing("gh: Label does not exist (HTTP 404)")).remove_label(REQUEST, "x")
    with pytest.raises(GhFailedError):
        GhGitHubWriter(FakeGhRunner.failing("HTTP 403")).remove_label(REQUEST, "x")


def test_ensure_label_fixed_color_and_duplicate_is_ok() -> None:
    runner = FakeGhRunner.returning("{}")
    GhGitHubWriter(runner).ensure_label("octo/target", "forge")
    assert runner.calls == [("api", "-X", "POST", "repos/octo/target/labels", "-f", "name=forge", "-f", "color=5319e7")]
    GhGitHubWriter(FakeGhRunner.failing("HTTP 422", '{"code":"already_exists"}')).ensure_label("octo/target", "forge")


def test_comment_body_is_one_unchanged_argument() -> None:
    body = '<!-- forge -->\nline two\n```json\n{"a":"$HOME `x`"}\n```\n-f evil=1'
    runner = FakeGhRunner.returning("{}")
    GhGitHubWriter(runner).comment(REQUEST, body)
    assert runner.calls == [("api", "-X", "POST", "repos/octo/target/issues/7/comments", "-f", "body=" + body)]


def test_failed_write_message_has_exit_code_and_bounded_stderr_only() -> None:
    error = None
    try:
        GhGitHubWriter(FakeGhRunner.failing("e" * 301)).comment(REQUEST, "SECRET-BODY")
    except GhFailedError as caught:
        error = caught
    assert error is not None and error.exit_code == 1
    assert error.args[0] == f"gh comment failed (1): {'e' * 300}..."
    assert "SECRET-BODY" not in str(error)


@pytest.mark.parametrize("label", ["", "   ", "..", "a\nb"])
def test_odd_label_refused_before_gh(label: str) -> None:
    runner = FakeGhRunner.returning("{}")
    writer = GhGitHubWriter(runner)
    with pytest.raises(ValueError):
        writer.add_label(REQUEST, label)
    with pytest.raises(ValueError):
        writer.remove_label(REQUEST, label)
    with pytest.raises(ValueError):
        writer.ensure_label("octo/target", label)
    assert runner.calls == []


def test_bad_request_and_empty_body_refused() -> None:
    runner = FakeGhRunner.returning("{}")
    writer = GhGitHubWriter(runner)
    with pytest.raises(ValueError):
        writer.comment(RequestRef("octo/target/../x", 1), "b")
    with pytest.raises(ValueError):
        writer.comment(RequestRef("octo/target", 0), "b")
    with pytest.raises(ValueError):
        writer.comment(REQUEST, "")
    with pytest.raises(ValueError):
        writer.ensure_label("nope", "x")
    assert runner.calls == []


def test_runner_nonzero_is_result_and_startup_error_propagates() -> None:
    assert GhResult(2, "out", "err").succeeded is False
    runner = FakeGhRunner(lambda _: (_ for _ in ()).throw(RuntimeError("startup")))
    with pytest.raises(RuntimeError, match="startup"):
        GhGitHubWriter(runner).comment(REQUEST, "body")
