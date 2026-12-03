"""Read-only GitHub adapter port, from IGitHubReader.cs:9-33."""

from typing import Protocol

from agentic_forge.application.ports.issue_comment import IssueComment
from agentic_forge.application.ports.pull_request_info import PullRequestInfo
from agentic_forge.application.ports.request_ref import RequestRef
from agentic_forge.domain.approval.writer_facts import WriterFacts


class GitHubReader(Protocol):
    """Reads target repository facts; failed lookups use the expected empty value."""

    def get_labels(self, request: RequestRef) -> set[str] | frozenset[str]: ...

    def get_requester(self, request: RequestRef) -> str: ...

    def get_comments(self, repository: str, number: int) -> list[IssueComment] | tuple[IssueComment, ...]: ...

    def find_open_plan_pull_request(self, request: RequestRef) -> PullRequestInfo | None: ...

    def get_changed_files(self, repository: str, pull_request: int) -> list[str] | tuple[str, ...] | None: ...

    def get_writer(self, repository: str, login: str) -> WriterFacts: ...

    def get_role_name(self, repository: str, login: str) -> str: ...
