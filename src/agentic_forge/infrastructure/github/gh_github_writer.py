"""Write labels and comments with gh, following GhGitHubWriter.cs:15-119."""

from urllib.parse import quote

from agentic_forge.application.ports.github_writer import GitHubWriter
from agentic_forge.application.ports.request_ref import RequestRef
from agentic_forge.infrastructure.github.gh_failed_error import GhFailedError
from agentic_forge.infrastructure.github.gh_inputs import is_label, is_repository
from agentic_forge.infrastructure.github.gh_result import GhResult
from agentic_forge.infrastructure.github.gh_runner import GhRunner


class GhGitHubWriter(GitHubWriter):
    """Synchronous GitHubWriter implementation, from GhGitHubWriter.cs:15-119."""

    def __init__(self, runner: GhRunner) -> None:
        if runner is None:
            raise TypeError("runner")
        self._runner = runner

    def add_label(self, request: RequestRef, label: str) -> None:
        self._check(request, label)
        self._run(
            "add label",
            "api",
            "-X",
            "POST",
            f"repos/{request.repository}/issues/{request.issue}/labels",
            "-f",
            f"labels[]={label}",
        )

    def remove_label(self, request: RequestRef, label: str) -> None:
        self._check(request, label)
        escaped_label = quote(label, safe="-_.~")
        path = f"repos/{request.repository}/issues/{request.issue}/labels/{escaped_label}"
        result = self._runner.run(("api", "-X", "DELETE", path))
        if not result.succeeded and not self._mentions(result, "HTTP 404"):
            raise GhFailedError("remove label", result)

    def ensure_label(self, repository: str, label: str) -> None:
        if not is_repository(repository):
            raise ValueError("The repository is not owner/name.")
        self._check_label(label)
        result = self._runner.run(
            ("api", "-X", "POST", f"repos/{repository}/labels", "-f", f"name={label}", "-f", "color=5319e7")
        )
        if not result.succeeded and not self._mentions(result, "already_exists"):
            raise GhFailedError("ensure label", result)

    def comment(self, request: RequestRef, body: str) -> None:
        self._check_request(request)
        if not body:
            raise ValueError("body")
        self._run(
            "comment",
            "api",
            "-X",
            "POST",
            f"repos/{request.repository}/issues/{request.issue}/comments",
            "-f",
            f"body={body}",
        )

    @staticmethod
    def _mentions(result: GhResult, phrase: str) -> bool:
        return phrase in result.stderr or phrase in result.stdout

    @staticmethod
    def _check_request(request: RequestRef) -> None:
        if request is None:
            raise TypeError("request")
        if request.issue <= 0 or not is_repository(request.repository):
            raise ValueError("The request is not owner/name and a positive issue number.")

    @staticmethod
    def _check_label(label: str) -> None:
        if not is_label(label):
            raise ValueError("The label is blank, too long or holds control characters.")

    @classmethod
    def _check(cls, request: RequestRef, label: str) -> None:
        cls._check_request(request)
        cls._check_label(label)

    def _run(self, operation: str, *arguments: str) -> None:
        result = self._runner.run(arguments)
        if not result.succeeded:
            raise GhFailedError(operation, result)
