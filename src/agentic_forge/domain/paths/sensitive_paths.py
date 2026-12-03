"""Sensitive path matching from AgenticForge.Domain/Paths/SensitivePaths.cs."""

from collections.abc import Iterable

from agentic_forge.domain.paths.repo_path import RepoPath
from agentic_forge.domain.text import remove_dotnet_whitespace


class SensitivePaths:
    """Parse and check sensitive prefixes following SensitivePaths.cs:11-75."""

    def __init__(self, configured: str | None) -> None:
        self._is_configured = configured is not None and configured != ""
        entries = (configured or "").replace(",", "\n").split("\n")
        self._prefixes = [folded for entry in entries if (folded := RepoPath.fold_of(remove_dotnet_whitespace(entry)))]

    @property
    def is_configured(self) -> bool:
        """Report non-empty configuration, as SensitivePaths.cs:18,31 specifies."""
        return self._is_configured

    def hits(self, paths: Iterable[str]) -> list[str]:
        """Return matching raw paths, as SensitivePaths.cs:34-52 specifies."""
        hits: list[str] = []
        for raw in paths:
            if not raw:
                continue
            path = RepoPath(raw)
            if path.is_traversal or self._is_under(path.folded_form, self._prefixes):
                hits.append(raw)
        return hits

    def unapproved(self, changed: Iterable[str], declared: Iterable[str]) -> list[str]:
        """Find uncovered paths, per SensitivePaths.cs:58-72."""
        covered = [RepoPath.fold_of(path) for path in self.hits(declared)]
        unapproved: list[str] = []
        for raw in self.hits(changed):
            path = RepoPath(raw)
            if path.is_traversal or not self._is_under(path.folded_form, covered):
                unapproved.append(raw)
        return unapproved

    @staticmethod
    def _is_under(folded: str, prefixes: Iterable[str]) -> bool:
        return any(folded == prefix or folded.startswith(f"{prefix}/") for prefix in prefixes)
