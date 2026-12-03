"""Checklist tests for RepoPath, following AgenticForge.Domain/Paths/RepoPath.cs."""

import pytest

from agentic_forge.domain.paths import RepoPath


@pytest.mark.parametrize(
    ("raw", "operation", "expected"),
    [
        pytest.param("  a/b/  ", "scope", "a/b", id="A1"),
        pytest.param("././A/b", "scope", "./A/b", id="A2"),
        pytest.param("/a/b", "scope", "a/b", id="A3"),
        pytest.param("//a//", "scope", "a", id="A4"),
        pytest.param("A/B", "scope", "A/B", id="A5"),
        pytest.param("a/./b", "scope", "a/./b", id="A6"),
        pytest.param("./", "scope", "", id="A7"),
        pytest.param("/", "scope", "", id="A8"),
        pytest.param("src\\app\\x.cs", "scope", "src\\app\\x.cs", id="A9"),
        pytest.param("src/cafe\u0301/x", "scope", "src/cafe\u0301/x", id="A10"),
        pytest.param("\x1fsrc/a", "scope", "\x1fsrc/a", id="A11"),
        pytest.param("a/../b", "scope", "a/../b", id="A12"),
        pytest.param("A/B", "fold", "a/b", id="A13"),
        pytest.param("././A/b", "fold", "./a/b", id="A14"),
        pytest.param("//a", "fold", "/a", id="A15"),
        pytest.param("/infra/x", "fold", "infra/x", id="A16"),
        pytest.param("a//", "fold", "a/", id="A17"),
        pytest.param("  a/b/  ", "fold", "  a/b/  ", id="A18"),
        pytest.param(".hidden", "fold", ".hidden", id="A19"),
        pytest.param("", "fold", "", id="A20"),
        pytest.param("CAFÉ/X", "fold", "café/x", id="A21"),
        pytest.param("ΑΣ/x", "fold", "ασ/x", id="A22"),
        pytest.param("a/../b", "traversal", True, id="A23"),
        pytest.param("file..txt", "traversal", True, id="A24"),
        pytest.param("a..b/x", "traversal", True, id="A25"),
        pytest.param("...", "traversal", True, id="A26"),
        pytest.param("src/../infra/c", "traversal", True, id="A27"),
        pytest.param("/../x", "traversal", True, id="A28"),
        pytest.param("..", "traversal", True, id="A29"),
        pytest.param("a/..", "traversal", True, id="A30"),
        pytest.param("./../x", "traversal", True, id="A31"),
        pytest.param(" ../x", "traversal", True, id="A32"),
        pytest.param("..\\x", "traversal", True, id="A33"),
        pytest.param("..hidden", "traversal", True, id="A34"),
        pytest.param(".", "traversal", False, id="A35"),
        pytest.param("./a", "traversal", False, id="A36"),
    ],
)
def test_repo_path_checklist(raw: str, operation: str, expected: str | bool) -> None:
    if operation == "scope":
        assert RepoPath.scope_of(raw) == expected
    elif operation == "fold":
        assert RepoPath.fold_of(raw) == expected
    else:
        assert RepoPath(raw).is_traversal is expected
