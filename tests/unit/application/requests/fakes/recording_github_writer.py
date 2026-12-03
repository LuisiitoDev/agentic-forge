"""Write recorder for apply tests, following Requests/RecordingGitHubWriter.cs:13-63."""

from agentic_forge.application.ports.issue_comment import IssueComment
from agentic_forge.application.ports.request_ref import RequestRef
from fakes.fake_github_reader import FakeGitHubReader


class WriteFailure(RuntimeError):
    """Synthetic writer exception carrying the failed call."""


class RecordingGitHubWriter:
    def __init__(self, reader: FakeGitHubReader, log: list[str]) -> None:
        self.reader = reader
        self.log = log
        self.fail_on: str | None = None
        self.bodies: list[str] = []

    def add_label(self, request: RequestRef, label: str) -> None:
        self._record(f"add:{label}")
        self.reader.labels.add(label)

    def remove_label(self, request: RequestRef, label: str) -> None:
        self._record(f"remove:{label}")
        self.reader.labels.discard(label)

    def ensure_label(self, repository: str, label: str) -> None:
        self._record(f"ensure:{label}")

    def comment(self, request: RequestRef, body: str) -> None:
        self._record("comment")
        self.bodies.append(body)
        comments = self.reader.comments.setdefault(request.issue, [])
        comments.append(IssueComment("forge[bot]", f"2026-12-01T10:{len(comments):02}:00Z", body))

    def _record(self, entry: str) -> None:
        if self.fail_on is not None and entry.startswith(self.fail_on):
            self.log.append(f"failed:{entry}")
            raise WriteFailure(f"write failed: {entry}")
        self.log.append(entry)
