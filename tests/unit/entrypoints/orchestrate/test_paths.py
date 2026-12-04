"""The path rules of orchestrate.cs:189-269, through the function API of paths.py."""

from __future__ import annotations

import pytest

from agentic_forge.entrypoints.orchestrate import paths


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        pytest.param("./Infra/b", "infra/b", id="lower-and-dot-slash"),
        pytest.param("././x", "./x", id="one-dot-slash-only"),
        pytest.param("/a", "a", id="leading-slash"),
        pytest.param("//a", "/a", id="one-leading-slash-only"),
        pytest.param("src//", "src/", id="one-trailing-slash-only"),
        pytest.param(".//a", "a", id="dot-slash-then-slash"),
        pytest.param("/./a", "./a", id="slash-first"),
        pytest.param("", "", id="empty"),
        pytest.param("./", "", id="dot-slash"),
        pytest.param("/", "", id="slash"),
        pytest.param("//", "", id="two-slashes"),
        pytest.param("\u00c9/X", "\u00e9/x", id="non-ascii-lower"),
    ],
)
def test_norm_path(path: str, expected: str) -> None:
    assert paths.norm_path(path) == expected


@pytest.mark.parametrize(
    ("items", "sensitive", "expected"),
    [
        pytest.param(
            ["infra/a", "infra-docs/x", "./Infra/b", "src/../infra/c", "src/ok"],
            "infra/, db",
            ["infra/a", "./Infra/b", "src/../infra/c"],
            id="segments-and-climbs",
        ),
        pytest.param(["infra"], "infra/", ["infra"], id="the-directory-itself"),
        pytest.param(["INFRA/main.bicep"], "infra/", ["INFRA/main.bicep"], id="case-insensitive"),
        pytest.param(["infra/x"], "INFRA/", ["infra/x"], id="prefix-case-insensitive"),
        pytest.param(["db/x"], "infra/\ndb", ["db/x"], id="newline-separator"),
        pytest.param(["docs/x", "infra/y"], " docs/ , infra/ ", ["docs/x", "infra/y"], id="whitespace-removed"),
        pytest.param(["mydir/x", "my dir/x"], "my dir/", ["mydir/x"], id="inner-whitespace-removed"),
        pytest.param(["infra/x", "src/../x"], ",", ["src/../x"], id="no-prefix-only-climbs"),
        pytest.param(["infra/x"], " ", [], id="blank-prefix"),
        pytest.param(["../x", "a/..", "..", "a/b/.."], "", ["../x", "a/..", "..", "a/b/.."], id="every-climb-form"),
        pytest.param(["..b", "a..b", ".../x"], "", [], id="dots-are-not-a-climb"),
        pytest.param(["", "infra/x"], "infra/", ["infra/x"], id="empty-path-skipped"),
        pytest.param([" infra/x"], "infra/", [], id="path-is-not-trimmed"),
        pytest.param(["infra/x"], "infra\x1c/", [], id="u001c-stays-in-a-prefix"),
        pytest.param(["infra/x"], "infra\u00a0/", ["infra/x"], id="nbsp-removed-from-a-prefix"),
        pytest.param(["infra/x"], "in\u2028fra/", ["infra/x"], id="line-separator-removed-from-a-prefix"),
    ],
)
def test_sensitive_hits(items: list[str], sensitive: str, expected: list[str]) -> None:
    assert paths.sensitive_hits(items, sensitive) == expected


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        pytest.param("./src/", "src", id="dot-slash-and-trailing"),
        pytest.param("/README.md", "README.md", id="leading-slash"),
        pytest.param("//src//", "src", id="all-slashes"),
        pytest.param("  ./a/  ", "a", id="trimmed-first"),
        pytest.param(" ./a", "a", id="trim-before-dot-slash"),
        pytest.param("\u00a0src\u00a0", "src", id="nbsp-trimmed"),
        pytest.param("\x1csrc", "\x1csrc", id="u001c-kept"),
        pytest.param("SRC/B", "SRC/B", id="case-kept"),
        pytest.param(".//a", "a", id="dot-slash-then-slashes"),
        pytest.param("././a", "./a", id="one-dot-slash-only"),
        pytest.param("/./a", "./a", id="slash-before-dot"),
        pytest.param("./", "", id="dot-slash"),
        pytest.param("/", "", id="slash"),
    ],
)
def test_norm_scope(path: str, expected: str) -> None:
    assert paths.norm_scope(path) == expected


@pytest.mark.parametrize(
    ("files", "allowed", "expected"),
    [
        pytest.param(
            [".forge/requests/12/plan.md", "src/a", "src2/b", "x"], ["src", "lib/"], ["src2/b", "x"], id="segments"
        ),
        pytest.param(["a", ".forge/requests/12/p"], [], ["a"], id="empty-allowed"),
        pytest.param(
            ["src/a", "README.md", "src/../.github/x", "SRC/b", ".forge/requests/12/../13/p.md"],
            ["./src/", "/README.md"],
            ["src/../.github/x", "SRC/b", ".forge/requests/12/../13/p.md"],
            id="normalised-allowed",
        ),
        pytest.param(["a"], ["/"], ["a"], id="slash-allows-nothing"),
        pytest.param(["a"], ["./", "", "  "], ["a"], id="empty-entries-dropped"),
        pytest.param(["README.md", "README.md/x", "README.mdx"], ["README.md"], ["README.mdx"], id="exact-and-under"),
        pytest.param(["../x", "a/..", "src/../a"], ["src", "a", ".."], ["../x", "a/..", "src/../a"], id="climbs"),
        pytest.param([".forge/requests/12"], [], [".forge/requests/12"], id="bare-plan-directory"),
        pytest.param([".forge/requests/12/"], [], [".forge/requests/12/"], id="plan-directory-with-slash"),
        pytest.param([".forge/requests/123/x"], [], [".forge/requests/123/x"], id="other-issue"),
        pytest.param([".Forge/requests/12/x"], [], [".Forge/requests/12/x"], id="plan-directory-case-sensitive"),
        pytest.param(["/.forge/requests/12/x", ".forge/requests/12/a/b"], [], [], id="plan-directory-files"),
        pytest.param(["./src2/b", " SRC/c ", "x"], ["src"], ["./src2/b", " SRC/c ", "x"], id="original-text-in-order"),
        pytest.param([" src/a ", "src//a"], ["src//"], [], id="trimmed-and-slashes"),
    ],
)
def test_scope_violations(files: list[str], allowed: list[str], expected: list[str]) -> None:
    assert paths.scope_violations(files, "12", allowed) == expected


@pytest.mark.parametrize(
    ("changed", "declared", "sensitive", "expected"),
    [
        pytest.param(
            ["src/a.cs", "src/auth/x.cs"], ["src/a.cs"], "infra/, src/auth", ["src/auth/x.cs"], id="uncovered"
        ),
        pytest.param(["src/auth/x.cs", "src/auth/y.cs"], ["src/auth/"], "infra/, src/auth", [], id="directory-covers"),
        pytest.param(["SRC/Auth/x.cs"], ["src/auth/x.cs"], "src/auth", [], id="case-insensitive"),
        pytest.param(["src/auth/x.cs"], ["src/auth/y.cs"], "src/auth", ["src/auth/x.cs"], id="other-file"),
        pytest.param(["src/a.cs"], [], "src/auth", [], id="not-sensitive"),
        pytest.param(["src/auth/login.cs"], ["src/"], "src/auth/", ["src/auth/login.cs"], id="ancestor-above-prefix"),
        pytest.param(["src/auth/../x"], ["src/auth/../x"], "src/auth", ["src/auth/../x"], id="climb-never-covered"),
        pytest.param(["src/auth/d/x"], ["src/auth"], "src/auth", [], id="ancestor-of-the-file"),
        pytest.param(["src/auth"], ["src/auth"], "src/auth", [], id="the-directory-itself"),
        pytest.param(["Src/Auth/b", "src/auth/a"], [], "src/auth", ["Src/Auth/b", "src/auth/a"], id="order-and-text"),
    ],
)
def test_unapproved_sensitive(changed: list[str], declared: list[str], sensitive: str, expected: list[str]) -> None:
    assert paths.unapproved_sensitive(changed, declared, sensitive) == expected
