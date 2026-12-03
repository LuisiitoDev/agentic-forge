"""Approved path scope checks from AgenticForge.Domain/Paths/PathScope.cs."""

from collections.abc import Iterable

from agentic_forge.domain.paths.repo_path import RepoPath


class PathScope:
    """Scope checker whose rules follow PathScope.cs:10-59."""

    def __init__(self, prefixes: list[str], request_folder: str) -> None:
        self._prefixes = prefixes
        self._request_folder = request_folder

    @classmethod
    def of(cls, approved_paths: Iterable[str], issue: str) -> "PathScope":
        """Build normalized approved prefixes as PathScope.cs:22-29 specifies."""
        prefixes = [normalized for path in approved_paths if path if (normalized := RepoPath.scope_of(path))]
        return cls(prefixes, f".forge/requests/{issue}/")

    def violations(self, changed_files: Iterable[str]) -> list[str]:
        """Return violations in order, as PathScope.cs:32-59 specifies."""
        violations: list[str] = []
        for raw in changed_files:
            path = RepoPath(raw)
            if path.is_traversal:
                violations.append(raw)
                continue
            scope = path.scope_form
            if scope.startswith(self._request_folder):
                continue
            if any(scope == prefix or scope.startswith(f"{prefix}/") for prefix in self._prefixes):
                continue
            violations.append(raw)
        return violations
