"""In-memory GitHub reader mirroring Requests/FakeGitHubReader.cs:11-57."""

from agentic_forge.application.ports.issue_comment import IssueComment
from agentic_forge.application.ports.pull_request_info import PullRequestInfo
from agentic_forge.application.ports.request_ref import RequestRef
from agentic_forge.domain.approval.writer_facts import WriterFacts


class FakeGitHubReader:
    """Mutable facts consumed by the two use cases."""

    def __init__(self) -> None:
        self.labels: set[str] = set()
        self.plan_pull_request: PullRequestInfo | None = None
        self.comments: dict[int, list[IssueComment]] = {}
        self.requester = "requester"
        self.writers: dict[str, WriterFacts] = {}
        self.roles: dict[str, str] = {}
        self.changed_files: list[str] | None = None
        self.calls: list[str] = []

    def get_labels(self, request: RequestRef) -> set[str]:
        return self.labels

    def get_requester(self, request: RequestRef) -> str:
        self.calls.append("get_requester")
        return self.requester

    def get_comments(self, repository: str, number: int) -> list[IssueComment]:
        return self.comments.get(number, [])

    def find_open_plan_pull_request(self, request: RequestRef) -> PullRequestInfo | None:
        return self.plan_pull_request

    def get_changed_files(self, repository: str, pull_request: int) -> list[str] | None:
        self.calls.append("get_changed_files")
        return self.changed_files

    def get_writer(self, repository: str, login: str) -> WriterFacts:
        self.calls.append("get_writer")
        return self.writers.get(login, WriterFacts(login, None, None))

    def get_role_name(self, repository: str, login: str) -> str:
        self.calls.append("get_role_name")
        return self.roles.get(login, "")
