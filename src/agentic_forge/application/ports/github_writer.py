"""GitHub write adapter port, from IGitHubWriter.cs:9-20."""

from typing import Protocol

from agentic_forge.application.ports.request_ref import RequestRef


class GitHubWriter(Protocol):
    """Writes labels and comments on the target repository."""

    def add_label(self, request: RequestRef, label: str) -> None: ...

    def remove_label(self, request: RequestRef, label: str) -> None: ...

    def ensure_label(self, repository: str, label: str) -> None: ...

    def comment(self, request: RequestRef, body: str) -> None: ...
