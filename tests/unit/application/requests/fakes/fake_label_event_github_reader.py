"""Narrow label/event test fake mirroring Requests/FakeLabelEventGitHubReader.cs:11-29."""

from agentic_forge.application.ports.issue_comment import IssueComment
from agentic_forge.application.ports.pull_request_info import PullRequestInfo
from agentic_forge.application.ports.request_ref import RequestRef
from agentic_forge.domain.approval.writer_facts import WriterFacts


class FakeLabelEventGitHubReader:
    """Provide only labels; reject every unrelated GitHub read."""

    def __init__(self) -> None:
        self.labels: set[str] = set()

    def get_labels(self, request: RequestRef) -> set[str]:
        return self.labels

    def get_requester(self, request: RequestRef) -> str:
        raise NotImplementedError("unsupported read: get_requester")

    def get_comments(self, repository: str, number: int) -> list[IssueComment]:
        raise NotImplementedError("unsupported read: get_comments")

    def find_open_plan_pull_request(self, request: RequestRef) -> PullRequestInfo | None:
        raise NotImplementedError("unsupported read: find_open_plan_pull_request")

    def get_changed_files(self, repository: str, pull_request: int) -> list[str] | None:
        raise NotImplementedError("unsupported read: get_changed_files")

    def get_writer(self, repository: str, login: str) -> WriterFacts:
        raise NotImplementedError("unsupported read: get_writer")

    def get_role_name(self, repository: str, login: str) -> str:
        raise NotImplementedError("unsupported read: get_role_name")
