"""Checklist tests for PathScope, following AgenticForge.Domain/Paths/PathScope.cs."""

import pytest

from agentic_forge.domain.paths import PathScope


@pytest.mark.parametrize(
    ("approved", "issue", "changed", "expected"),
    [
        pytest.param([""], "12", ["a"], ["a"], id="B1"),
        pytest.param(["./src/app/"], "12", ["src/app/x"], [], id="B2"),
        pytest.param(["  "], "12", ["a"], ["a"], id="B3"),
        pytest.param(["/"], "12", ["a"], ["a"], id="B4"),
        pytest.param(["src /app"], "12", ["src/app/x"], ["src/app/x"], id="B5"),
        pytest.param(["src\\app"], "12", ["src/app/x"], ["src/app/x"], id="B6"),
        pytest.param(["src/app"], "12", ["src/app/x.cs"], [], id="B7"),
        pytest.param(
            ["src/app"],
            "12",
            ["src/application/x.cs"],
            ["src/application/x.cs"],
            id="B8",
        ),
        pytest.param(["src/app"], "12", ["src/app"], [], id="B9"),
        pytest.param(["src/app"], "12", ["SRC/app/x.cs"], ["SRC/app/x.cs"], id="B10"),
        pytest.param(["src/app"], "12", ["./src/app/x"], [], id="B11"),
        pytest.param(["src/app"], "12", ["/src/app/x"], [], id="B12"),
        pytest.param(["src/app"], "12", [" src/app/x.cs "], [], id="B13"),
        pytest.param(["src/app"], "12", ["src/app/"], [], id="B14"),
        pytest.param(["src"], "12", [""], [""], id="B15"),
        pytest.param(["src"], "12", ["   "], ["   "], id="B16"),
        pytest.param(["a"], "12", ["a/../b"], ["a/../b"], id="B17"),
        pytest.param([], "12", [".forge/requests/12/plan.md"], [], id="B18"),
        pytest.param(
            [],
            "12",
            [".forge/requests/120/plan.md"],
            [".forge/requests/120/plan.md"],
            id="B19",
        ),
        pytest.param([], "12", [".forge/requests/12"], [".forge/requests/12"], id="B20"),
        pytest.param([], "12", ["./.forge/requests/12/plan.md"], [], id="B21"),
        pytest.param(
            [],
            "12",
            [".FORGE/requests/12/plan.md"],
            [".FORGE/requests/12/plan.md"],
            id="B22",
        ),
        pytest.param([], "12", ["a"], ["a"], id="B23"),
        pytest.param([], "12", ["lib/b", "lib/a", "lib/b"], ["lib/b", "lib/a", "lib/b"], id="B24"),
        pytest.param(["src/café"], "12", ["src/cafe\u0301/x"], ["src/cafe\u0301/x"], id="B25"),
    ],
)
def test_path_scope_checklist(approved: list[str], issue: str, changed: list[str], expected: list[str]) -> None:
    assert PathScope.of(approved, issue).violations(changed) == expected
