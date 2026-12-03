"""Checklist tests for SensitivePaths, following AgenticForge.Domain/Paths/SensitivePaths.cs."""

import pytest

from agentic_forge.domain.paths import SensitivePaths


@pytest.mark.parametrize(
    ("row", "configured", "action", "paths", "declared", "expected"),
    [
        pytest.param("C1", None, "configured", [], [], False, id="C1"),
        pytest.param("C2", "", "configured", [], [], False, id="C2"),
        pytest.param("C3", "   ", "configured", [], [], True, id="C3"),
        pytest.param(
            "C4",
            "infra/, src/b\nlib/",
            "hits",
            ["infra/a", "src/b/x", "lib/y"],
            [],
            ["infra/a", "src/b/x", "lib/y"],
            id="C4",
        ),
        pytest.param("C5", " in fra ", "hits", ["infra/x"], [], ["infra/x"], id="C5"),
        pytest.param(
            "C6",
            "infra/\rsrc/",
            "hits",
            ["infra/src/x", "src/x"],
            [],
            ["infra/src/x"],
            id="C6",
        ),
        pytest.param("C7", "./INFRA/", "hits", ["infra/x"], [], ["infra/x"], id="C7"),
        pytest.param("C8", "/", "hits", ["x"], [], [], id="C8"),
        pytest.param("C9", "./", "hits", ["x"], [], [], id="C9"),
        pytest.param(
            "C10",
            "infra/,,src/",
            "hits",
            ["infra/x", "src/x"],
            [],
            ["infra/x", "src/x"],
            id="C10",
        ),
        pytest.param("C11", "infra", "hits", [""], [], [], id="C11"),
        pytest.param("C12", "infra/", "hits", ["src/../x"], [], ["src/../x"], id="C12"),
        pytest.param("C13", "infra/", "hits", ["file..txt"], [], ["file..txt"], id="C13"),
        pytest.param("C14", "infra/", "hits", ["infra/x"], [], ["infra/x"], id="C14"),
        pytest.param("C15", "infra/", "hits", ["infra-docs/x"], [], [], id="C15"),
        pytest.param("C16", "src/auth", "hits", ["src/authz/x"], [], [], id="C16"),
        pytest.param("C17", "INFRA/", "hits", ["infra/X"], [], ["infra/X"], id="C17"),
        pytest.param("C18", "infra", "hits", ["./infra/x"], [], ["./infra/x"], id="C18"),
        pytest.param("C19", "infra", "hits", ["/infra/x"], [], ["/infra/x"], id="C19"),
        pytest.param("C20", "infra", "hits", [" infra/x"], [], [], id="C20"),
        pytest.param("C21", "infra/", "hits", ["infra"], [], ["infra"], id="C21"),
        pytest.param("C22", "infra/", "hits", ["infra/"], [], ["infra/"], id="C22"),
        pytest.param("C23", "infra", "hits", ["   "], [], [], id="C23"),
        pytest.param("C24", "infra", "hits", ["infra /x"], [], [], id="C24"),
        pytest.param("C25", "CAFÉ/", "hits", ["café/x"], [], ["café/x"], id="C25"),
        pytest.param("C26", "", "hits", ["infra/x", "../x"], [], ["../x"], id="C26"),
        pytest.param("C27", "infra", "unapproved", ["infra/a/b"], ["infra"], [], id="C27"),
        pytest.param("C28", "infra/", "unapproved", ["infra/x"], ["src/"], ["infra/x"], id="C28"),
        pytest.param(
            "C29",
            "infra/",
            "unapproved",
            ["infra/b"],
            ["infra/a"],
            ["infra/b"],
            id="C29",
        ),
        pytest.param("C30", "infra/", "unapproved", ["infra/x"], [], ["infra/x"], id="C30"),
        pytest.param("C31", "infra/", "unapproved", ["infra/x"], ["infra/"], [], id="C31"),
        pytest.param("C32", "infra/", "unapproved", ["infra/x"], ["infra/x"], [], id="C32"),
        pytest.param("C33", "infra/", "unapproved", ["infra/x"], ["INFRA/X"], [], id="C33"),
        pytest.param(
            "C34",
            "infra/",
            "unapproved",
            ["infra/../infra/x"],
            ["infra/"],
            ["infra/../infra/x"],
            id="C34",
        ),
        pytest.param("C35", "infra/", "unapproved", ["src/a.cs"], [], [], id="C35"),
        pytest.param(
            "C36",
            "infra/",
            "unapproved",
            ["infra/x"],
            ["  infra/x"],
            ["infra/x"],
            id="C36",
        ),
        pytest.param(
            "C37",
            "infra/",
            "unapproved",
            ["infra/x"],
            ["infra/../x"],
            ["infra/x"],
            id="C37",
        ),
    ],
)
def test_sensitive_paths_checklist(
    row: str,
    configured: str | None,
    action: str,
    paths: list[str],
    declared: list[str],
    expected: bool | list[str],
) -> None:
    sensitive = SensitivePaths(configured)
    if action == "configured":
        assert sensitive.is_configured is expected
    elif action == "hits":
        assert sensitive.hits(paths) == expected
    else:
        assert sensitive.unapproved(paths, declared) == expected
