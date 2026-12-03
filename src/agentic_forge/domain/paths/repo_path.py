"""Repository path forms from AgenticForge.Domain/Paths/RepoPath.cs."""

from dataclasses import dataclass

from agentic_forge.domain.text import dotnet_trim, invariant_lower


@dataclass(frozen=True)
class RepoPath:
    """Raw path with scope, sensitive, and traversal forms from RepoPath.cs:14-57."""

    raw: str

    @property
    def scope_form(self) -> str:
        """Return the scope form defined by RepoPath.cs:28-37."""
        return self.scope_of(self.raw)

    @property
    def folded_form(self) -> str:
        """Return the sensitive form defined by RepoPath.cs:39-57."""
        return self.fold_of(self.raw)

    @property
    def is_traversal(self) -> bool:
        """Check for ordinal ``..`` anywhere, as RepoPath.cs:22-26 specifies."""
        return ".." in self.raw

    @staticmethod
    def scope_of(raw: str) -> str:
        """Normalize scope paths as RepoPath.cs:28-37 specifies."""
        value = dotnet_trim(raw)
        if value.startswith("./"):
            value = value[2:]
        return value.lstrip("/").rstrip("/")

    @staticmethod
    def fold_of(raw: str) -> str:
        """Normalize sensitive paths as RepoPath.cs:39-57 specifies."""
        value = invariant_lower(raw)
        if value.startswith("./"):
            value = value[2:]
        if value.startswith("/"):
            value = value[1:]
        if value.endswith("/"):
            value = value[:-1]
        return value
