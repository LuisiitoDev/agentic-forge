"""The result readers of orchestrate.cs:66-187, through the function API of results.py."""

from __future__ import annotations

import pytest

from agentic_forge.entrypoints.orchestrate import results
from agentic_forge.entrypoints.orchestrate.comment import Comment


def comment(body: str) -> Comment:
    return Comment(body, "", "")


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        pytest.param("```yaml\nx\ny\n```", ["x", "y"], id="basic"),
        pytest.param("```yaml\nx\n```\n```yaml\ny\n```", ["x"], id="second-fence-ignored"),
        pytest.param("```yaml\nx\n```yaml\ny\n```", ["x", "y"], id="yaml-line-inside-fence-is-not-a-close"),
        pytest.param("```yaml\nx", ["x"], id="unclosed"),
        pytest.param("```YAML\nx\n```", [], id="case-sensitive"),
        pytest.param("  ```yaml\nx\n```", [], id="column-zero-only"),
        pytest.param("```yaml extra\nx\n```", ["x"], id="info-string-allowed"),
        pytest.param("```json\n{}\n```\n```yaml\nx\n```", ["x"], id="json-fence-skipped"),
        pytest.param("```yaml\r\nx\r\n```\r\n", ["x\r"], id="crlf-keeps-the-carriage-return"),
        pytest.param("", [], id="empty"),
        pytest.param("no fence", [], id="no-fence"),
    ],
)
def test_yaml_block(body: str, expected: list[str]) -> None:
    assert results.yaml_block(body) == expected


@pytest.mark.parametrize(
    ("lines", "expected"),
    [
        pytest.param(["status: complete"], "complete", id="plain"),
        pytest.param(['status: "complete"'], "complete", id="double-quotes"),
        pytest.param(["status: 'x'"], "'x'", id="single-quotes-kept"),
        pytest.param(['status: "x'], "x", id="lone-leading-quote"),
        pytest.param(["status: x  # why"], "x", id="comment"),
        pytest.param(["status: #foo"], "#foo", id="hash-without-space-kept"),
        pytest.param(["status: x  "], "x  ", id="not-trimmed"),
        pytest.param(["  status: x"], "", id="indented-is-not-the-key"),
        pytest.param(["status: a", "status: b"], "a", id="first-wins"),
        pytest.param(["other: a"], "", id="absent"),
        pytest.param(["status:\u00a0x"], "x", id="nbsp-is-whitespace"),
        pytest.param(["status:\u2028x"], "x", id="line-separator-is-whitespace"),
        pytest.param(["status:\x1cx"], "\x1cx", id="u001c-is-not-whitespace"),
        pytest.param(["status: x\r"], "x\r", id="cr-kept"),
    ],
)
def test_yaml_field(lines: list[str], expected: str) -> None:
    assert results.yaml_field(lines, "status") == expected


@pytest.mark.parametrize(
    ("lines", "expected"),
    [
        pytest.param(["tasks:", "  app: 3"], "3", id="plain"),
        pytest.param(["tasks:", "  app: 3  # c"], "3", id="comment"),
        pytest.param(["tasks:", "  app:3"], "3", id="no-space"),
        pytest.param(["tasks:", "  apple: 3"], "", id="prefix-key"),
        pytest.param(["tasks: x", "  app: 3"], "", id="header-needs-empty-value"),
        pytest.param(["tasks:", "app: 3"], "", id="needs-indent"),
        pytest.param(["other:", "  app: 9", "tasks:", "  infra: 2"], "", id="other-parent"),
        pytest.param(["tasks:", "x:", "tasks:", "  app: 2"], "2", id="reenter"),
        pytest.param(["tasks:", "  app: 1", "  app: 2"], "1", id="first-wins"),
        pytest.param(["tasks:", "  app: 2\r"], "2\r", id="cr-kept"),
        pytest.param(["tasks:\r", "  app: 2"], "2", id="header-with-cr"),
        pytest.param(["tasks:", "\x1c", "  app: 1"], "", id="u001c-ends-the-parent"),
        pytest.param(["tasks:", "\u00a0app: 1"], "1", id="nbsp-indent"),
        pytest.param(["tasks:", "", "   ", "  app: 1"], "1", id="blank-lines-stay-inside"),
    ],
)
def test_yaml_nested(lines: list[str], expected: str) -> None:
    assert results.yaml_nested(lines, "tasks", "app") == expected


@pytest.mark.parametrize(
    ("lines", "expected"),
    [
        pytest.param(["paths:", "  - a/b.cs", "  - c/d"], ["a/b.cs", "c/d"], id="block"),
        pytest.param(["paths:", "- a", "- b"], ["a", "b"], id="column-zero-items"),
        pytest.param(["paths:", '  - "a b"', "  - 'd/e'", "  - f # c"], ["a b", "d/e", "f"], id="scalars"),
        pytest.param(["paths:", "  - a", "tasks:", "  - b"], ["a"], id="ends-at-next-key"),
        pytest.param(["paths:", "  - a", "", "  \t", "  - b"], ["a", "b"], id="blank-lines"),
        pytest.param(["paths:", "  app: src"], None, id="nested-map"),
        pytest.param(["paths:", "  -b"], None, id="dash-needs-space"),
        pytest.param(["paths: src/a"], None, id="scalar"),
        pytest.param(['paths: [a, "b c"]  # why'], ["a", "b c"], id="flow"),
        pytest.param(["paths: [ a , 'b c' ]"], ["a", "b c"], id="flow-spaced"),
        pytest.param(["paths: []"], [], id="flow-empty"),
        pytest.param(["paths: [ ]"], [], id="flow-blank"),
        pytest.param(['paths: ["a # b"]'], None, id="flow-hash-in-item"),
        pytest.param(["paths: [a"], None, id="flow-unclosed"),
        pytest.param(["other: 1"], [], id="absent"),
        pytest.param(["  paths:", "    - a"], [], id="indented-key-is-absent"),
        pytest.param(["paths:"], [], id="bare-header"),
        pytest.param(["paths:", "  - "], [""], id="empty-item"),
        pytest.param(["paths:\r", "  - a\r", "  - b\r", "\r"], ["a", "b"], id="crlf"),
        pytest.param(["paths:", "  - a", "paths:", "  - b"], ["a"], id="first-block-only"),
        pytest.param(["paths:", "  - a", "x:", "paths:", "  - b"], ["a"], id="no-reentry"),
        pytest.param(["paths:", "  - a", "\x1c", "  - b"], ["a"], id="u001c-is-not-blank"),
        pytest.param(["paths:", "  -\x1ca"], None, id="u001c-after-dash"),
        pytest.param(["paths:", "  -\u00a0a"], ["a"], id="nbsp-after-dash"),
        pytest.param(["paths:", "  - \u00a0a\u00a0"], ["a"], id="nbsp-trimmed"),
        pytest.param(["paths:", "  - a\x1c"], ["a\x1c"], id="u001c-not-trimmed"),
        pytest.param(["paths:", '  - "'], ['"'], id="single-quote-char"),
    ],
)
def test_yaml_list(lines: list[str], expected: list[str] | None) -> None:
    assert results.yaml_list(lines, "paths") == expected


def test_status_and_tasks_read_the_first_fence_only() -> None:
    body = "## x\n```yaml\nstatus: ready\ntasks:\n  app: 3\n```\nstatus: later\n```yaml\nstatus: second\n```"
    assert results.status(comment(body)) == "ready"
    assert results.tasks(comment(body), "app") == "3"
    assert results.tasks(comment(body), "infra") == ""


def test_status_and_tasks_of_a_body_without_a_fence() -> None:
    assert results.status(comment("status: x")) == ""
    assert results.tasks(comment("tasks:\n  app: 1"), "app") == ""


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        pytest.param("3", 3, id="digit"),
        pytest.param("007", 7, id="leading-zeros"),
        pytest.param("", 0, id="empty"),
        pytest.param(None, 0, id="none"),
        pytest.param("x1", 0, id="text"),
        pytest.param(" 3 ", 0, id="spaces"),
        pytest.param("2\r", 0, id="cr"),
        pytest.param("3\n", 0, id="trailing-newline"),
        pytest.param("-3", 0, id="minus"),
        pytest.param("+3", 0, id="plus"),
        pytest.param("\u0663", 0, id="arabic-indic-digit"),
        pytest.param("\uff13", 0, id="fullwidth-digit"),
        pytest.param("9" * 20, 10**20 - 1, id="beyond-int64-is-exact"),
        pytest.param("9" * 30, 10**30 - 1, id="beyond-uint64-is-exact"),
    ],
)
def test_as_count(value: str | None, expected: int) -> None:
    assert results.as_count(value) == expected


@pytest.mark.parametrize(
    ("created", "started", "expected"),
    [
        pytest.param("2026-11-18T10:00:00Z", "2026-11-18T10:00:00Z", True, id="equal"),
        pytest.param("2026-11-18T10:00:00Z", "2026-11-18T09:59:00Z", True, id="newer"),
        pytest.param("2026-11-18T10:00:00Z", "2026-11-18T10:00:01Z", False, id="older"),
        pytest.param("anything", "", True, id="no-start"),
        pytest.param("", "x", False, id="no-creation"),
        pytest.param("\U00010000", "\uffff", False, id="astral-sorts-below-u+ffff"),
        pytest.param("\uffff", "\U00010000", True, id="u+ffff-sorts-above-astral"),
        pytest.param("2026-11-18T10:00:00+01:00", "2026-11-18T10:00:00Z", False, id="offset-compares-by-character"),
    ],
)
def test_fresh(created: str, started: str, expected: bool) -> None:
    assert results.fresh(created, started) is expected
