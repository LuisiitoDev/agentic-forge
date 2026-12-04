"""One case per row of checklist 6a (the pure parts of orchestrate.cs): ids A<n> for rule rows 1-107, AT<n> for the
test rows T1-T13 and AL<n> for the test rows L1-L21. Rows 84-89 (Count, IntEnv, TryTime) belong to part B."""

from __future__ import annotations

import io
import json
from collections.abc import Callable
from pathlib import Path

import pytest

from agentic_forge.entrypoints.orchestrate import dotnet_errors, dotnet_parse, main, paths, results
from agentic_forge.entrypoints.orchestrate.comment import Comment
from agentic_forge.entrypoints.orchestrate.results import S
from agentic_forge.entrypoints.orchestrate.test_hook import serve
from agentic_forge.entrypoints.orchestrate.token_budget import token_budget

Case = tuple[Callable[[], object], object]

NOT_WS = "[^" + S[1:-1] + "]"  # .NET `[^\s]`
FENCE = "```"


def comment(body: str) -> Comment:
    return Comment(body, "", "")


def yaml_body(*lines: str) -> str:
    return FENCE + "yaml\n" + "\n".join(lines) + "\n" + FENCE


def block(*lines: str) -> list[str]:
    return list(lines)


def hook(*requests: dict[str, object]) -> str:
    output = io.StringIO()
    assert serve(io.StringIO("".join(json.dumps(r) + "\n" for r in requests)), output) == 0
    return output.getvalue()


# ---------------------------------------------------------------- A1-A3: Starts and Uncomment (lines 69, 71)
@pytest.mark.parametrize(
    ("read", "expected"),
    [
        pytest.param(lambda: results._starts("  x", NOT_WS), False, id="A1"),
        pytest.param(lambda: results._starts("", S + "*$"), True, id="A1-empty-line"),
        pytest.param(lambda: results._starts("x  ", "  "), False, id="A1-anchored-at-the-start"),
        pytest.param(lambda: results._starts("xb", "a|b"), False, id="A1-alternation-is-grouped"),
        pytest.param(lambda: results._uncomment("a  # c"), "a", id="A2"),
        pytest.param(lambda: results._uncomment("a#b"), "a#b", id="A2-no-space"),
        pytest.param(lambda: results._uncomment("#x"), "#x", id="A2-at-start"),
        pytest.param(lambda: results._uncomment("a\xa0# c"), "a", id="A2-nbsp"),
        pytest.param(lambda: results._uncomment("a\u2028# c"), "a", id="A2-line-separator"),
        pytest.param(lambda: results._uncomment("a\x1f# c"), "a\x1f# c", id="A2-u001f-is-not-whitespace"),
        pytest.param(lambda: results._uncomment("a # b # c"), "a", id="A2-first-hash-wins"),
        pytest.param(lambda: results._uncomment("x  # c\r"), "x", id="A3"),
        pytest.param(lambda: results._uncomment("x\r"), "x\r", id="A3-cr-kept"),
        pytest.param(
            lambda: results.status(comment(yaml_body("status: ready-for-review").replace("\n", "\r\n"))),
            "ready-for-review\r",
            id="A3-status-of-a-crlf-block",
        ),
    ],
)
def test_starts_and_uncomment(read: Callable[[], object], expected: object) -> None:
    assert read() == expected


# ---------------------------------------------------------------- A4-A9: YamlBlock (lines 74-93)
@pytest.mark.parametrize(
    ("body", "expected"),
    [
        pytest.param(f"{FENCE}yaml\nx\ny\n{FENCE}", ["x", "y"], id="A4"),
        pytest.param(f"{FENCE}YAML\nx\n{FENCE}", [], id="A5"),
        pytest.param(f"  {FENCE}yaml\nx\n{FENCE}", [], id="A5-indented"),
        pytest.param(f"{FENCE}yaml extra\nx\n{FENCE}", ["x"], id="A5-info-string"),
        pytest.param(f"{FENCE}json\n{{}}\n{FENCE}\n{FENCE}yaml\nx\n{FENCE}", ["x"], id="A6"),
        pytest.param(f"{FENCE}yaml\nx\n{FENCE}\n{FENCE}yaml\ny\n{FENCE}\nz", ["x"], id="A7"),
        pytest.param(f"{FENCE}yaml\nx\n{FENCE}yaml\ny\n{FENCE}", ["x", "y"], id="A7-yaml-line-inside-the-fence"),
        pytest.param(f"{FENCE}yaml\nx\ny", ["x", "y"], id="A8"),
        pytest.param("plain text", [], id="A9"),
        pytest.param(f"{FENCE}yaml\r\nx\r\n{FENCE}\r\n", ["x\r"], id="A9-crlf-keeps-the-cr"),
    ],
)
def test_yaml_block(body: str, expected: list[str]) -> None:
    assert results.yaml_block(body) == expected


def test_a9_status_and_tasks_of_a_body_without_a_fence() -> None:
    assert results.status(comment("status: x")) == ""
    assert results.tasks(comment("tasks:\n  app: 1"), "app") == ""


# ---------------------------------------------------------------- A10-A17: YamlField (lines 96-106)
@pytest.mark.parametrize(
    ("lines", "expected"),
    [
        pytest.param(block("  status: x"), "", id="A10"),
        pytest.param(block('status: "complete"'), "complete", id="A11"),
        pytest.param(block("status: 'x'"), "'x'", id="A12"),
        pytest.param(block('status: "x'), "x", id="A13"),
        pytest.param(block("status: #foo"), "#foo", id="A14"),
        pytest.param(block("status:  # c"), "# c", id="A14-whitespace-is-eaten-before-the-hash"),
        pytest.param(block("status: complete  "), "complete  ", id="A15"),
        pytest.param(block("status: x\r"), "x\r", id="A15-cr"),
        pytest.param(block("status:\r"), "", id="A15-cr-only-is-eaten-by-the-key-whitespace"),
        pytest.param(block("other: x"), "", id="A16"),
        pytest.param(block("status: a", "status: b"), "a", id="A17"),
        pytest.param(block("status:\xa0x"), "x", id="A11-nbsp-after-the-colon"),
        pytest.param(block("status:\u2028x"), "x", id="A11-line-separator-after-the-colon"),
        pytest.param(block("status:\x1cx"), "\x1cx", id="A11-u001c-after-the-colon"),
        pytest.param(block("status:\x1fx"), "\x1fx", id="A11-u001f-after-the-colon"),
    ],
)
def test_yaml_field(lines: list[str], expected: str) -> None:
    assert results.yaml_field(lines, "status") == expected


# ---------------------------------------------------------------- A18-A24: YamlNested (lines 109-128)
@pytest.mark.parametrize(
    ("lines", "key", "expected"),
    [
        pytest.param(block("tasks: x", "  app: 3"), "app", "", id="A18"),
        pytest.param(block("tasks:   ", "  app: 3"), "app", "3", id="A18-trailing-spaces"),
        pytest.param(block("tasks:\r", "  app: 3"), "app", "3", id="A18-cr"),
        pytest.param(block("other:", "  app: 9", "tasks:", "  infra: 2"), "app", "", id="A19"),
        pytest.param(block("other:", "  app: 9", "tasks:", "  infra: 2"), "infra", "2", id="A19-infra"),
        pytest.param(block("tasks:", "app: 3"), "app", "", id="A19-needs-indent"),
        pytest.param(block("tasks:", "\tapp: 3"), "app", "3", id="A19-tab-indent"),
        pytest.param(block("tasks:", "  app: 3"), "app", "3", id="A20"),
        pytest.param(block("tasks:", "  app:3"), "app", "3", id="A20-no-space"),
        pytest.param(block("tasks:", "  apple: 3"), "app", "", id="A20-longer-key"),
        pytest.param(block("tasks:", "  app: 2\r"), "app", "2\r", id="A21"),
        pytest.param(block("tasks:", "  app: 3  # c"), "app", "3", id="A21-comment"),
        pytest.param(block("tasks:", "  app: 3  "), "app", "3  ", id="A21-not-trimmed"),
        pytest.param(block("x: 1"), "app", "", id="A23-missing-parent"),
        pytest.param(block("tasks:", "  infra: 1"), "app", "", id="A23-missing-key"),
        pytest.param(block("tasks:", "  app: 1", "  app: 2"), "app", "1", id="A24"),
        pytest.param(block("tasks:", "x:", "tasks:", "  app: 2"), "app", "2", id="A19-reenter-after-leaving"),
        pytest.param(block("tasks:", "x:", "  app: 2"), "app", "", id="A19-left-and-not-reentered"),
        pytest.param(block("tasks:", "\x1c", "  app: 1"), "app", "", id="A19-u001c-line-leaves-the-parent"),
        pytest.param(block("tasks:", "\x1f", "  app: 1"), "app", "", id="A19-u001f-line-leaves-the-parent"),
        pytest.param(block("tasks:", "\xa0", "  app: 1"), "app", "1", id="A19-nbsp-line-is-blank"),
        pytest.param(block("tasks:", "\u2028", "  app: 1"), "app", "1", id="A19-line-separator-line-is-blank"),
        pytest.param(block("tasks:", "\xa0app: 1"), "app", "1", id="A19-nbsp-indent"),
        pytest.param(block("tasks:", "\x1capp: 1"), "app", "", id="A19-u001c-is-not-an-indent"),
    ],
)
def test_yaml_nested(lines: list[str], key: str, expected: str) -> None:
    assert results.yaml_nested(lines, "tasks", key) == expected


def test_a22_tasks_reads_the_first_fence_only() -> None:
    body = yaml_body("tasks:", "  app: 3") + "\n" + yaml_body("tasks:", "  app: 9")
    assert results.tasks(comment(body), "app") == "3"


# ---------------------------------------------------------------- A25-A40: Scalar and YamlList (lines 130-176)
@pytest.mark.parametrize(
    ("lines", "expected"),
    [
        pytest.param(block("paths:", '  - "a b/c"', "  - 'd/e'"), ["a b/c", "d/e"], id="A25"),
        pytest.param(block("paths:", "  - \xa0x\xa0"), ["x"], id="A25-nbsp-trimmed"),
        pytest.param(block("paths:", "  - x\x1c"), ["x\x1c"], id="A25-u001c-not-trimmed"),
        pytest.param(block("paths:", "  - \"a'"), ["\"a'"], id="A25-mismatched-quotes"),
        pytest.param(block("paths:", '  - "a"  # c'), ["a"], id="A25-comment-then-quotes"),
        pytest.param(block("paths:", '  - "'), ['"'], id="A26"),
        pytest.param(block("other: 1"), [], id="A27"),
        pytest.param(block("paths:", "  - a/b.cs", "  - c/d"), ["a/b.cs", "c/d"], id="A28"),
        pytest.param(block("paths:", "- a", "- b"), ["a", "b"], id="A28-column-zero-items"),
        pytest.param(block("paths:", "  - a", "tasks:", "  - not-a-path"), ["a"], id="A29"),
        pytest.param(block("paths:", "  - a", "", "   ", "  - b"), ["a", "b"], id="A30"),
        pytest.param(block("paths:", "  - a", "\x1c", "  - b"), ["a"], id="A30-u001c-line-ends-the-block"),
        pytest.param(block("paths:", "  - a", "\xa0", "  - b"), ["a", "b"], id="A30-nbsp-line-is-blank"),
        pytest.param(block("paths:", "  app: src"), None, id="A31"),
        pytest.param(block("paths:", "  -b"), None, id="A32"),
        pytest.param(block("paths:", "  -"), None, id="A32-dash-alone"),
        pytest.param(block("paths:", "  -\x1ca"), None, id="A32-u001c-after-dash"),
        pytest.param(block("paths:", "-\x1ca"), [], id="A32-u001c-after-dash-at-column-zero"),
        pytest.param(block("paths:", "  -\xa0a"), ["a"], id="A32-nbsp-after-dash"),
        pytest.param(block("paths: src/a"), None, id="A33"),
        pytest.param(block('paths: [a, "b c"]  # why'), ["a", "b c"], id="A34"),
        pytest.param(block("paths: [ a , 'b c' ]"), ["a", "b c"], id="A34-spaced"),
        pytest.param(block("paths: []"), [], id="A34-empty"),
        pytest.param(block("paths: [ ]"), [], id="A34-blank"),
        pytest.param(block("paths: [a,,b]"), ["a", "", "b"], id="A34-empty-item"),
        pytest.param(block("paths: [a]x"), None, id="A34-text-after-bracket"),
        pytest.param(block('paths: ["a # b"]'), None, id="A35"),
        pytest.param(block("paths:"), [], id="A36"),
        pytest.param(block("paths:", "tasks:", "  - x"), [], id="A36-next-key"),
        pytest.param(block("paths:", "  - "), [""], id="A37"),
        pytest.param(block("paths:\r", "  - a\r", "  - b\r", "\r"), ["a", "b"], id="A38"),
        pytest.param(block("paths:", "  - a", "paths:", "  - b"), ["a"], id="A39"),
        pytest.param(block("paths:", "  - a", "x:", "paths:", "  - b"), ["a"], id="A39-no-reentry"),
        pytest.param(block("  paths:", "    - a"), [], id="A40"),
        pytest.param(block("  paths: [a]"), [], id="A40-flow"),
    ],
)
def test_yaml_list(lines: list[str], expected: list[str] | None) -> None:
    assert results.yaml_list(lines, "paths") == expected


# ---------------------------------------------------------------- A41-A42: Status and Tasks (lines 178-180)
def test_a41_status_reads_the_first_fence_only() -> None:
    body = yaml_body("status: ready") + "\n### Summary\nstatus: not-this-one\n" + yaml_body("status: second")
    assert results.status(comment(body)) == "ready"


def test_a42_status_and_tasks_do_not_check_the_heading() -> None:
    body = yaml_body("status: ready", "tasks:", "  app: 1")
    assert results.status(comment(body)) == "ready"
    assert results.tasks(comment("## Whatever\n" + body), "app") == "1"


# ---------------------------------------------------------------- A43-A46: AsCount (lines 182-183)
@pytest.mark.parametrize(
    ("value", "expected"),
    [
        pytest.param("3", 3, id="A43"),
        pytest.param("", 0, id="A43-empty"),
        pytest.param(None, 0, id="A43-none"),
        pytest.param("x1", 0, id="A43-text"),
        pytest.param("-3", 0, id="A43-minus"),
        pytest.param("+3", 0, id="A43-plus"),
        pytest.param("3\n", 0, id="A43-trailing-newline"),
        pytest.param("007", 7, id="A44"),
        pytest.param("0" * 25, 0, id="A44-only-zeros"),
        pytest.param("99999999999999999999", 99999999999999999999, id="A45"),
        pytest.param("9" * 40, 10**40 - 1, id="A45-more-digits"),
        pytest.param(" 3 ", 0, id="A46"),
        pytest.param("2\r", 0, id="A46-cr"),
        pytest.param("\u0663", 0, id="A46-arabic-indic-digit"),
        pytest.param("\uff13", 0, id="A46-fullwidth-digit"),
        pytest.param("\u00b2", 0, id="A46-superscript-two"),
    ],
)
def test_as_count(value: str | None, expected: int) -> None:
    assert results.as_count(value) == expected


def test_a45_a_count_of_5000_digits_is_exact() -> None:
    # BigInteger.Parse has no digit limit; Python's int() has one (4300 digits).
    assert results.as_count("9" * 5000) == 10**5000 - 1


# ---------------------------------------------------------------- A47-A49: Fresh (line 186)
@pytest.mark.parametrize(
    ("created", "started", "expected"),
    [
        pytest.param("2026-11-18T10:00:00Z", "2026-11-18T10:00:00Z", True, id="A47"),
        pytest.param("2026-11-18T10:00:00Z", "2026-11-18T10:00:01Z", False, id="A47-stale"),
        pytest.param("2026-11-18T10:00:00Z", "2026-11-18T09:59:00Z", True, id="A47-newer"),
        pytest.param("2026-11-18T10:00:00+01:00", "2026-11-18T10:00:00Z", False, id="A48-offset-by-character"),
        pytest.param("2026-11-18T10:00:00.5Z", "2026-11-18T10:00:00Z", False, id="A48-fraction-by-character"),
        pytest.param("\U00010000", "\uffff", False, id="A48-astral-below-u+ffff"),
        pytest.param("\uffff", "\U00010000", True, id="A48-u+ffff-above-astral"),
        pytest.param("2026-11-18T10:00:00Z", "", True, id="A49"),
        pytest.param("", "", True, id="A49-both-empty"),
        pytest.param("", "x", False, id="A49-empty-creation"),
    ],
)
def test_fresh(created: str, started: str, expected: bool) -> None:
    assert results.fresh(created, started) is expected


# ---------------------------------------------------------------- A50-A54: NormPath (lines 194-201)
@pytest.mark.parametrize(
    ("path", "expected"),
    [
        pytest.param("./Infra/b", "infra/b", id="A50"),
        pytest.param("\u00c9X", "\u00e9x", id="A50-non-ascii"),
        pytest.param("./src/x", "src/x", id="A51"),
        pytest.param("././x", "./x", id="A51-twice"),
        pytest.param("/a", "a", id="A52"),
        pytest.param("//a", "/a", id="A52-twice"),
        pytest.param(".//a", "a", id="A52-after-dot-slash"),
        pytest.param("src//", "src/", id="A53"),
        pytest.param("src/", "src", id="A53-once"),
        pytest.param("", "", id="A54"),
        pytest.param("./", "", id="A54-dot-slash"),
        pytest.param("/", "", id="A54-slash"),
    ],
)
def test_norm_path(path: str, expected: str) -> None:
    assert paths.norm_path(path) == expected


# ---------------------------------------------------------------- A55-A63: Climbs, Under, SensitiveHits
@pytest.mark.parametrize(
    ("items", "sensitive", "expected"),
    [
        pytest.param(["src/../infra/c"], "infra/", ["src/../infra/c"], id="A55"),
        pytest.param(
            ["../x", "a/..", "..", "a/b/..", "a/../b"], "", ["../x", "a/..", "..", "a/b/..", "a/../b"], id="A55-forms"
        ),
        pytest.param(["..b", "a..b", ".../x", "a/..b/c"], "", [], id="A56"),
        pytest.param(["infra-docs/x"], "infra", [], id="A57"),
        pytest.param(["infra", "infra/x"], "infra/", ["infra", "infra/x"], id="A57-the-directory-and-under"),
        pytest.param(["infra/x", "docs/y", "db/z"], "infra/, db", ["infra/x", "db/z"], id="A58"),
        pytest.param(["docs/x", "infra/y"], " docs/ , infra/ ", ["docs/x", "infra/y"], id="A58-spaces"),
        pytest.param(["db/x", "infra/y"], "infra/\ndb", ["db/x", "infra/y"], id="A58-newline"),
        pytest.param(["db/x"], "infra/,\r\ndb", ["db/x"], id="A58-crlf"),
        pytest.param(["infra/x"], ",,\n,", [], id="A58-empty-entries"),
        pytest.param(["mydir/x", "my dir/x"], "my dir/", ["mydir/x"], id="A59"),
        pytest.param(["infra/x"], "in\xa0fra/", ["infra/x"], id="A59-nbsp"),
        pytest.param(["infra/x"], "in\u2028fra/", ["infra/x"], id="A59-line-separator"),
        pytest.param(["infra/x"], "in\x1cfra/", [], id="A59-u001c-is-not-whitespace"),
        pytest.param(["infra/x"], "infra\x1f/", [], id="A59-u001f-is-not-whitespace"),
        pytest.param(["./Infra/b"], "infra/", ["./Infra/b"], id="A60"),
        pytest.param(["", "infra/x"], "infra/", ["infra/x"], id="A61"),
        pytest.param(["INFRA/main.bicep"], "infra/", ["INFRA/main.bicep"], id="A62"),
        pytest.param(["infra/x"], "INFRA/", ["infra/x"], id="A62-prefix"),
        pytest.param(["infra/x"], ",", [], id="A63"),
        pytest.param(["infra/x"], " ", [], id="A63-blank"),
        pytest.param(["src/../x"], ",", ["src/../x"], id="A63-climb"),
    ],
)
def test_sensitive_hits(items: list[str], sensitive: str, expected: list[str]) -> None:
    assert paths.sensitive_hits(items, sensitive) == expected


# ---------------------------------------------------------------- A64-A71: NormScope and ScopeViolations
@pytest.mark.parametrize(
    ("path", "expected"),
    [
        pytest.param("./src/", "src", id="A64"),
        pytest.param("/README.md", "README.md", id="A64-leading-slash"),
        pytest.param("  ./a/  ", "a", id="A64-trim"),
        pytest.param("\xa0src\xa0", "src", id="A64-nbsp"),
        pytest.param("\u2028src\u2028", "src", id="A64-line-separator"),
        pytest.param("\x1csrc", "\x1csrc", id="A64-u001c-kept"),
        pytest.param("SRC/B", "SRC/B", id="A64-case-kept"),
        pytest.param("././a", "./a", id="A64-one-dot-slash"),
        pytest.param("//src//", "src", id="A65"),
        pytest.param(".//a//", "a", id="A65-after-dot-slash"),
    ],
)
def test_norm_scope(path: str, expected: str) -> None:
    assert paths.norm_scope(path) == expected


@pytest.mark.parametrize(
    ("files", "allowed", "expected"),
    [
        pytest.param(["src/../.github/x", "src/a"], ["src"], ["src/../.github/x"], id="A66"),
        pytest.param(["../x", "a/.."], ["src", "a", "/"], ["../x", "a/.."], id="A66-forms"),
        pytest.param([".forge/requests/12/plan.md", ".forge/requests/12/a/b"], [], [], id="A67"),
        pytest.param([".forge/requests/12/../13/p.md"], [], [".forge/requests/12/../13/p.md"], id="A67-climb-first"),
        pytest.param([".forge/requests/12"], [], [".forge/requests/12"], id="A67-bare-directory"),
        pytest.param([".forge/requests/12/"], [], [".forge/requests/12/"], id="A67-directory-with-slash"),
        pytest.param([".forge/requests/123/x"], [], [".forge/requests/123/x"], id="A67-other-issue"),
        pytest.param(["a", "./a"], ["/"], ["a", "./a"], id="A68"),
        pytest.param(["a"], ["./", "", "  "], ["a"], id="A68-more-empty-entries"),
        pytest.param(["src/a", "src2/b", "src"], ["src"], ["src2/b"], id="A69"),
        pytest.param(["SRC/b"], ["src"], ["SRC/b"], id="A69-case-sensitive"),
        pytest.param(["README.md", "README.mdx"], ["/README.md"], ["README.mdx"], id="A69-exact-file"),
        pytest.param(["a"], [], ["a"], id="A70"),
        pytest.param(["./src2/b", "x", " SRC/c "], ["src"], ["./src2/b", "x", " SRC/c "], id="A71"),
    ],
)
def test_scope_violations(files: list[str], allowed: list[str], expected: list[str]) -> None:
    assert paths.scope_violations(files, "12", allowed) == expected


# ---------------------------------------------------------------- A72-A77: UnapprovedSensitive (lines 257-268)
@pytest.mark.parametrize(
    ("changed", "declared", "sensitive", "expected"),
    [
        pytest.param(["src/auth/login.cs"], ["src/"], "src/auth/", ["src/auth/login.cs"], id="A72"),
        pytest.param(["src/auth/x.cs", "src/auth/y.cs"], ["src/auth/"], "src/auth/", [], id="A73"),
        pytest.param(["src/auth"], ["src/auth"], "src/auth", [], id="A73-the-directory-itself"),
        pytest.param(["src/auth/../x"], ["src/auth/../x"], "src/auth", ["src/auth/../x"], id="A74"),
        pytest.param(["src/a.cs"], [], "infra/, src/auth", [], id="A75"),
        pytest.param(
            ["src/a.cs", "src/auth/x.cs"], ["src/a.cs"], "infra/, src/auth", ["src/auth/x.cs"], id="A75-only-sensitive"
        ),
        pytest.param(["SRC/Auth/x.cs"], ["src/auth/x.cs"], "src/auth", [], id="A76"),
        pytest.param(["src/auth/x.cs"], ["SRC/AUTH/"], "src/auth", [], id="A76-declared-uppercase"),
        pytest.param(["src/auth/x.cs"], ["src/auth/y.cs"], "src/auth", ["src/auth/x.cs"], id="A77"),
        pytest.param(
            ["Src/Auth/b", "src/auth/a"], [], "src/auth", ["Src/Auth/b", "src/auth/a"], id="A77-order-and-text"
        ),
    ],
)
def test_unapproved_sensitive(changed: list[str], declared: list[str], sensitive: str, expected: list[str]) -> None:
    assert paths.unapproved_sensitive(changed, declared, sensitive) == expected


# ---------------------------------------------------------------- A78-A83: TokenBudget (lines 1031-1038)
@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        pytest.param("", 3300, id="A78"),
        pytest.param("x", 3300, id="A78-text"),
        pytest.param(None, 3300, id="A78-none"),
        pytest.param("30", 30, id="A79"),
        pytest.param("99999", 3300, id="A79-capped"),
        pytest.param(" 60 ", 60, id="A79-trimmed"),
        pytest.param("\xa030\xa0", 30, id="A79-nbsp-trimmed"),
        pytest.param("\x1c30", 3300, id="A79-u001c-not-trimmed"),
        pytest.param("3\n0", 3300, id="A79-inner-newline"),
        pytest.param("0", 0, id="A80"),
        pytest.param("-5", 3300, id="A81"),
        pytest.param("+5", 3300, id="A81-plus"),
        pytest.param("9" * 20, 3300, id="A82"),
        pytest.param("0" * 23 + "30", 30, id="A82-leading-zeros-are-not-an-overflow"),
        pytest.param("\u0663\u0660", 3300, id="A83"),
        pytest.param("\uff13\uff10", 3300, id="A83-fullwidth"),
    ],
)
def test_token_budget(raw: str | None, expected: int) -> None:
    assert token_budget(raw) == expected


def test_a82_a_budget_of_5000_digits_is_3300() -> None:
    # long.TryParse fails on it, so 3300; Python's int() refuses more than 4300 digits.
    assert token_budget("9" * 5000) == 3300


# ---------------------------------------------------------------- A90-A107: the test hook (lines 53-56, 1123-1164)
def test_a90_main_test_serves_the_hook(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps({"fn": "token_budget", "args": ["7"]}) + "\n"))
    assert main(["--test"]) == 0
    assert capsys.readouterr().out == "@@7\n"


def test_a91_one_answer_line_per_request_until_the_end_of_input() -> None:
    assert hook({"fn": "fresh", "args": ["a", "a"]}, {"fn": "fresh", "args": ["a", "b"]}) == "@@true\n@@false\n"
    assert hook() == ""


@pytest.mark.parametrize(
    "line",
    [
        pytest.param("not json", id="A92"),
        pytest.param("", id="A92-blank-line"),
        pytest.param('{"fn": "fresh"}', id="A92-no-args"),
    ],
)
def test_a92_a_malformed_request_aborts_without_an_answer(line: str) -> None:
    output = io.StringIO()
    with pytest.raises((ValueError, TypeError, KeyError)):
        serve(io.StringIO(line + "\n"), output)
    assert output.getvalue() == ""


@pytest.mark.parametrize(
    ("request_", "expected"),
    [
        pytest.param({"fn": "paths_of", "args": [yaml_body("paths: [x]")]}, '@@["x"]\n', id="A93"),
        pytest.param({"fn": "result_status", "args": [yaml_body("status: ready")]}, '@@"ready"\n', id="A94"),
        pytest.param({"fn": "result_tasks", "args": [yaml_body("tasks:", "  app: 2"), "app"]}, '@@"2"\n', id="A95"),
        pytest.param({"fn": "fresh", "args": ["a", "a"]}, "@@true\n", id="A96"),
        pytest.param({"fn": "as_count", "args": ["7"]}, "@@7\n", id="A97"),
        pytest.param({"fn": "sensitive_hits", "args": [["infra/a"], "infra/"]}, '@@["infra/a"]\n', id="A98"),
        pytest.param({"fn": "scope_violations_of", "args": [["x"], "12", []]}, '@@["x"]\n', id="A99"),
        pytest.param({"fn": "unapproved_sensitive", "args": [["s/x"], [], "s/"]}, '@@["s/x"]\n', id="A100"),
        pytest.param({"fn": "token_budget", "args": ["30"]}, "@@30\n", id="A101"),
        pytest.param({"fn": "paths_of", "args": [yaml_body("paths: value")]}, "@@null\n", id="A104-null"),
        pytest.param({"fn": "paths_of", "args": ["none"]}, "@@[]\n", id="A104-list"),
        pytest.param(
            {"fn": "as_count", "args": ["9223372036854775807"]}, "@@9223372036854775807\n", id="A97-int64-max"
        ),
        pytest.param(
            {"fn": "result_status", "args": [yaml_body("status: '<x+&>'")]},
            '@@"\\u0027\\u003Cx\\u002B\\u0026\\u003E\\u0027"\n',
            id="A105",
        ),
        pytest.param(
            {"fn": "result_status", "args": [yaml_body("status: \u00e9")]}, '@@"\\u00E9"\n', id="A105-non-ascii"
        ),
        pytest.param(
            {"fn": "result_status", "args": [yaml_body("status: \U0001f600")]}, '@@"\\uD83D\\uDE00"\n', id="A105-astral"
        ),
    ],
)
def test_hook_functions_and_encoding(request_: dict[str, object], expected: str) -> None:
    assert hook(request_) == expected


def test_a102_an_unknown_fn_aborts_without_an_answer() -> None:
    output = io.StringIO()
    with pytest.raises(ValueError, match="unknown fn nope"):
        serve(io.StringIO(json.dumps({"fn": "nope", "args": []}) + "\n"), output)
    assert output.getvalue() == ""


def test_a103_as_count_beyond_int64_aborts_without_an_answer() -> None:
    output = io.StringIO()
    with pytest.raises(OverflowError):
        serve(io.StringIO(json.dumps({"fn": "as_count", "args": ["9" * 20]}) + "\n"), output)
    assert output.getvalue() == ""


def test_a107_the_hook_writes_nothing_but_answers() -> None:
    out = hook({"fn": "fresh", "args": ["a", "a"]}, {"fn": "as_count", "args": ["x"]}, {"fn": "paths_of", "args": [""]})
    assert out.endswith("\n")
    assert all(line.startswith("@@") for line in out.splitlines())
    assert len(out.splitlines()) == 3


# ---------------------------------------------------------------- AT1-AT13: the test rows of test_orchestrate_dotnet_parse.py  # noqa: E501
PLANNER = (
    "## Planner result: #12\n\n"
    + yaml_body("status: ready-for-review", "tasks:", "  app: 3", "  infra: 1", "paths:", "  - src/a.cs")
    + "\n### Summary\nstatus: not-this-one\n"
)


def test_at1_planner_fields() -> None:
    assert results.status(comment(PLANNER)) == "ready-for-review"
    assert results.tasks(comment(PLANNER), "app") == "3"
    assert results.tasks(comment(PLANNER), "infra") == "1"


def test_at2_quoted_status_and_later_text() -> None:
    body = yaml_body('status: "complete"') + "\nstatus: blocked\n"
    assert results.status(comment(body)) == "complete"


def test_at3_no_block() -> None:
    assert results.status(comment("just text")) == ""


def test_at4_no_tasks() -> None:
    assert results.tasks(comment(yaml_body("status: x")), "app") == ""


def test_at5_scoped_parent() -> None:
    body = yaml_body("other:", "  app: 9", "tasks:", "  infra: 2")
    assert results.tasks(comment(body), "app") == ""
    assert results.tasks(comment(body), "infra") == "2"


@pytest.mark.parametrize(
    ("created", "started", "expected"),
    [
        pytest.param("2026-11-18T10:00:00Z", "2026-11-18T09:59:00Z", True, id="AT6-newer"),
        pytest.param("2026-11-18T10:00:00Z", "2026-11-18T10:00:00Z", True, id="AT6-same"),
        pytest.param("2026-11-18T10:00:00Z", "2026-11-18T10:00:01Z", False, id="AT6-older"),
    ],
)
def test_at6_fresh(created: str, started: str, expected: bool) -> None:
    assert results.fresh(created, started) is expected


@pytest.mark.parametrize(
    ("lines", "expected"),
    [
        pytest.param(block("paths:", "  - a/b.cs", "  - c/d"), ["a/b.cs", "c/d"], id="AT7-basic"),
        pytest.param(block("paths:", '  - "a b/c"', "  - 'd/e'"), ["a b/c", "d/e"], id="AT7-quotes"),
        pytest.param(block("paths:", "  - a/b  # why"), ["a/b"], id="AT7-comment"),
        pytest.param(block("paths:", "  - a", "tasks:", "  - not-a-path"), ["a"], id="AT7-ends-at-next-key"),
        pytest.param(block("tasks:", "  app: 1"), [], id="AT7-absent"),
        pytest.param(block('paths: [a, "b c"]'), ["a", "b c"], id="AT7-flow"),
        pytest.param(block("paths: []"), [], id="AT7-empty-flow"),
        pytest.param(block("paths: src/a"), None, id="AT7-scalar-is-unreadable"),
        pytest.param(block("paths:", "  app: src"), None, id="AT7-nested-map-is-unreadable"),
    ],
)
def test_at7_lists(lines: list[str], expected: list[str] | None) -> None:
    assert results.yaml_list(lines, "paths") == expected


@pytest.mark.parametrize(
    ("value", "expected"), [("3", 3), ("", 0), ("x1", 0)], ids=["AT9-digit", "AT9-empty", "AT9-text"]
)
def test_at9_counts(value: str, expected: int) -> None:
    assert results.as_count(value) == expected


def test_at10_sensitive_hits() -> None:
    files = ["infra/a", "infra-docs/x", "./Infra/b", "src/../infra/c", "src/ok"]
    assert paths.sensitive_hits(files, "infra/, db") == ["infra/a", "./Infra/b", "src/../infra/c"]


def test_at11_scope() -> None:
    files = [".forge/requests/12/plan.md", "src/a", "src2/b", "x"]
    assert paths.scope_violations(files, "12", ["src", "lib/"]) == ["src2/b", "x"]
    assert paths.scope_violations(["a", "b"], "12", []) == ["a", "b"]


def test_at12_scope_matches_validate_changes() -> None:
    files = ["src/a", "README.md", "src/../.github/x", "SRC/b", ".forge/requests/12/../13/p.md"]
    assert paths.scope_violations(files, "12", ["./src/", "/README.md"]) == [
        "src/../.github/x",
        "SRC/b",
        ".forge/requests/12/../13/p.md",
    ]


@pytest.mark.parametrize(
    ("changed", "declared", "expected"),
    [
        pytest.param(["src/a.cs", "src/auth/x.cs"], ["src/a.cs"], ["src/auth/x.cs"], id="AT13-uncovered"),
        pytest.param(["src/auth/x.cs", "src/auth/y.cs"], ["src/auth/"], [], id="AT13-directory"),
        pytest.param(["SRC/Auth/x.cs"], ["src/auth/x.cs"], [], id="AT13-case"),
        pytest.param(["src/auth/x.cs"], ["src/auth/y.cs"], ["src/auth/x.cs"], id="AT13-other-file"),
        pytest.param(["src/a.cs"], [], [], id="AT13-not-sensitive"),
    ],
)
def test_at13_unapproved_sensitive(changed: list[str], declared: list[str], expected: list[str]) -> None:
    assert paths.unapproved_sensitive(changed, declared, "infra/, src/auth") == expected


# ---------------------------------------------------------------- AL1-AL21: reader-level behaviour
YAML = ("status: complete", "tasks:", "  app: 2", "  infra: 1", "paths:", "  - src/a.cs", "  - docs/plan")
JSON_FENCE = FENCE + 'json\n{"contractVersion": 1, "status": "blocked"}\n' + FENCE
SHAPES = {
    "yaml-only": yaml_body(*YAML),
    "heading-first": "## Planner result: #12\n\n" + yaml_body(*YAML),
    "json-before": JSON_FENCE + "\n" + yaml_body(*YAML),
    "json-after": yaml_body(*YAML) + "\n" + JSON_FENCE,
    "commit-line": yaml_body(*YAML) + "\nPlan commit: 0123456789abcdef0123456789abcdef01234567\n",
    "trailing-text": yaml_body(*YAML) + "\n### Summary\nstatus: not-this-one\npaths:\n  - evil/x\n",
}


@pytest.mark.parametrize("body", SHAPES.values(), ids=[f"AL1-{name}" for name in SHAPES])
def test_al1_every_shape_reads_the_same_facts(body: str) -> None:
    assert results.status(comment(body)) == "complete"
    assert results.tasks(comment(body), "app") == "2"
    assert results.tasks(comment(body), "infra") == "1"
    assert results.yaml_list(results.yaml_block(body), "paths") == ["src/a.cs", "docs/plan"]


def test_al2_the_planner_reads_are_not_empty() -> None:
    body = yaml_body("status: ready-for-review", "tasks:", "  infra: 1", "paths:", "  - src/a.cs", "  - docs/plan")
    assert results.status(comment(body)) == "ready-for-review"
    assert results.yaml_list(results.yaml_block(body), "paths") == ["src/a.cs", "docs/plan"]
    assert results.as_count(results.tasks(comment(body), "infra")) == 1


def test_al3_the_json_fence_is_never_read_as_yaml() -> None:
    block_lines = results.yaml_block(SHAPES["json-before"])
    assert not any("{" in line or "contractVersion" in line for line in block_lines)
    only_json = JSON_FENCE
    assert results.status(comment(only_json)) == ""
    assert results.yaml_list(results.yaml_block(only_json), "paths") == []


def test_al5_the_json_status_is_never_the_yaml_status() -> None:
    assert results.status(comment(SHAPES["json-before"])) == "complete"
    assert results.status(comment(SHAPES["json-after"])) == "complete"


def test_al6_crlf_reads_as_the_lf_shape_in_crlf() -> None:
    body = SHAPES["heading-first"].replace("\n", "\r\n")
    assert results.status(comment(body)) == "complete\r"
    assert results.tasks(comment(body), "app") == "2\r"
    assert results.yaml_list(results.yaml_block(body), "paths") == ["src/a.cs", "docs/plan"]


def test_al10_the_crlf_mis_read_of_orchestrate_cs_is_kept() -> None:
    body = yaml_body("status: ready-for-review", "tasks:", "  app: 2").replace("\n", "\r\n")
    assert results.status(comment(body)) == "ready-for-review\r"
    assert results.tasks(comment(body), "app") == "2\r"
    assert results.as_count(results.tasks(comment(body), "app")) == 0


def test_al13_a_ba_result_reads_complete() -> None:
    body = "## BA result: #12\n" + yaml_body("status: complete") + "\nPlan commit: abc\n"
    assert results.status(comment(body)) == "complete"


def test_al14_a_planner_result_reads_ready_for_review() -> None:
    assert results.status(comment(PLANNER)) == "ready-for-review"


def test_al15_approval_reads_tasks_and_paths() -> None:
    assert results.as_count(results.tasks(comment(PLANNER), "app")) == 3
    assert results.as_count(results.tasks(comment(PLANNER), "infra")) == 1
    zero = yaml_body("tasks:", "  app: 0")
    assert results.as_count(results.tasks(comment(zero), "app")) == 0


def test_al16_the_coder_scope_is_the_plan_paths() -> None:
    plan_paths = ["src/a.cs"]
    assert paths.scope_violations(["src/a.cs", ".forge/requests/12/plan.md"], "12", plan_paths) == []
    assert paths.scope_violations(["src/x.cs"], "12", plan_paths) == ["src/x.cs"]


def test_al17_reviewer_verdicts() -> None:
    assert results.status(comment(yaml_body("status: pass"))) == "pass"
    assert results.status(comment(yaml_body("status: changes-requested"))) == "changes-requested"


def test_al18_an_adversarial_body_does_not_change_the_reads() -> None:
    body = (
        yaml_body("status: ready-for-review", "paths:", "  - src/a.cs")
        + "\nstatus: complete\npaths:\n  - evil/x\n"
        + yaml_body("status: blocked", "paths:", "  - evil/x")
    )
    assert results.status(comment(body)) == "ready-for-review"
    assert results.yaml_list(results.yaml_block(body), "paths") == ["src/a.cs"]
    assert paths.scope_violations(["evil/x"], "12", ["src/a.cs"]) == ["evil/x"]


# ---------------------------------------------------------------- A84-A89: Count, IntEnv, TryTime
def test_a84_count_reads_digits_and_anything_else_as_zero() -> None:
    assert (dotnet_parse.count("12"), dotnet_parse.count("x"), dotnet_parse.count(""), dotnet_parse.count("1x")) == (
        12,
        0,
        0,
        0,
    )


def test_a85_count_saturates_to_long_max() -> None:
    assert dotnet_parse.count("9223372036854775807") == dotnet_parse.LONG_MAX
    assert dotnet_parse.count("9" * 40) == dotnet_parse.LONG_MAX


def test_a86_int_env_signs_and_errors() -> None:
    assert (dotnet_parse.int_env("+5"), dotnet_parse.int_env("-5"), dotnet_parse.int_env(" 7 ")) == (5, -5, 7)
    for bad in ("", "1_000", "1e3", "\u0661\u0662"):
        with pytest.raises(dotnet_errors.FormatException):
            dotnet_parse.int_env(bad)
    for big in ("2147483648", "-2147483649"):
        with pytest.raises(dotnet_errors.OverflowException):
            dotnet_parse.int_env(big)


@pytest.mark.parametrize("setting", ['"AWAIT_FIND_TRIES", "9"', '"AWAIT_MAX", "5400"', '"FORGE_MAX_STAGES", "12"'])
def test_a87_int_env_defaults(setting: str) -> None:
    root = Path(__file__).resolve().parents[4]
    assert setting in (root / ".github/forge/orchestrate.cs").read_text(encoding="utf-8")
    assert setting.replace('"', "'") in (root / "src/agentic_forge/entrypoints/orchestrate/orchestrator.py").read_text(
        encoding="utf-8"
    ).replace('"', "'")


def test_a88_try_time() -> None:
    moment = dotnet_parse.try_time("2026-11-18T09:00:00Z")
    assert moment is not None and moment.year == 2026 and moment.tzinfo is not None
    assert dotnet_parse.try_time("2026-02-30T00:00:00Z") is None
    assert dotnet_parse.try_time("2026-11-18 09:00:00") is None


def test_a89_try_time_digit_counts_and_ranges() -> None:
    for bad in (
        "26-11-18T09:00:00Z",
        "2026-1-18T09:00:00Z",
        "2026-11-18T24:00:00Z",
        "2026-11-18T09:00:60Z",
        "0000-01-01T00:00:00Z",
    ):
        assert dotnet_parse.try_time(bad) is None
    assert dotnet_parse.try_time("0001-01-01T00:00:00Z") is not None


# ---------------------------------------------------------------- rows not covered here
SKIPPED = [
    ("A106", "design row: a new return type needs a JsonSerializable entry in C#; Python's dumps has no registry"),
    (
        "AT8",
        "compares orchestrate.cs with agent_yaml.py (under .github/, not a package): a parity harness, not a unit test",
    ),
    ("AL4", "deliver.plan_commit_of, not orchestrate.cs"),
    ("AL7", "deliver.plan_commit_of in CRLF, not orchestrate.cs"),
    ("AL8", "agent_yaml.py, not orchestrate.cs"),
    ("AL9", "orchestrate.py, not orchestrate.cs"),
    ("AL11", "choose_model.py, not orchestrate.cs"),
    ("AL12", "deliver.py, not orchestrate.cs"),
    ("AL19", "choose_model.py, not orchestrate.cs"),
    ("AL20", "fetch_request.py, not orchestrate.cs"),
    ("AL21", "build_status.py, not orchestrate.cs"),
]


@pytest.mark.parametrize(
    "reason",
    [pytest.param(reason, id=row, marks=pytest.mark.skip(reason=reason)) for row, reason in SKIPPED],
)
def test_rows_not_covered_here(reason: str) -> None:
    raise AssertionError(reason)
