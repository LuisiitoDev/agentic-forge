"""Read GitHub facts with gh, following GhGitHubReader.cs:19-204."""

from agentic_forge.application.ports.github_reader import GitHubReader
from agentic_forge.application.ports.issue_comment import IssueComment
from agentic_forge.application.ports.pull_request_info import PullRequestInfo
from agentic_forge.application.ports.request_ref import RequestRef
from agentic_forge.domain.approval.writer_facts import WriterFacts
from agentic_forge.domain.text import dotnet_trim
from agentic_forge.infrastructure.github.gh_inputs import is_login, is_repository, is_sha
from agentic_forge.infrastructure.github.gh_json import parse_strings, parse_values, text
from agentic_forge.infrastructure.github.gh_runner import GhRunner


class GhGitHubReader(GitHubReader):
    """Synchronous implementation of GitHubReader, from GhGitHubReader.cs:19-204."""

    def __init__(self, runner: GhRunner) -> None:
        if runner is None:
            raise TypeError("runner")
        self._runner = runner

    def _try(self, *arguments: str) -> str | None:
        try:
            result = self._runner.run(arguments)
            return result.stdout if result.succeeded else None
        except InterruptedError:
            raise
        except RuntimeError:
            return None
        except OSError as error:
            if isinstance(error, TimeoutError):
                raise
            return None

    @staticmethod
    def _valid(request: RequestRef | None) -> bool:
        return request is not None and request.issue > 0 and is_repository(request.repository)

    def get_labels(self, request: RequestRef) -> set[str]:
        if not self._valid(request):
            return set()
        output = self._try(
            "api", f"repos/{request.repository}/issues/{request.issue}/labels", "--paginate", "--jq", ".[].name | @json"
        )
        names = parse_strings(output) if output is not None else None
        return set(names) if names is not None else set()

    def get_requester(self, request: RequestRef) -> str:
        if not self._valid(request):
            return ""
        output = self._try("api", f"repos/{request.repository}/issues/{request.issue}", "--jq", ".user.login")
        login = dotnet_trim(output) if output is not None else None
        return login if is_login(login) else ""

    def get_comments(self, repository: str, number: int) -> list[IssueComment]:
        if not is_repository(repository) or number <= 0:
            return []
        output = self._try("api", f"repos/{repository}/issues/{number}/comments", "--paginate", "--jq", ".[]")
        values = parse_values(output) if output is not None else None
        if values is None:
            return []
        comments: list[IssueComment] = []
        for value in values:
            created = text(value, "created_at")
            if created is None:
                return []
            user = value.get("user") if isinstance(value, dict) else None
            comments.append(IssueComment(text(user, "login"), created, text(value, "body") or ""))
        return comments

    def find_open_plan_pull_request(self, request: RequestRef) -> PullRequestInfo | None:
        if not self._valid(request):
            return None
        owner = request.repository.split("/", 1)[0]
        output = self._try(
            "api",
            f"repos/{request.repository}/pulls?head={owner}:forge/issue-{request.issue}&state=open",
            "--jq",
            ".[0] // empty | {number: .number, sha: .head.sha}",
        )
        if output is None or not dotnet_trim(output):
            return None
        values = parse_values(output)
        if values is None or len(values) != 1 or not isinstance(values[0], dict):
            return None
        item = values[0]
        number, sha = item.get("number"), text(item, "sha")
        if type(number) is not int or number <= 0 or number > 2147483647 or not is_sha(sha):
            return None
        return PullRequestInfo(number, sha)

    def get_changed_files(self, repository: str, pull_request: int) -> list[str] | None:
        if not is_repository(repository) or pull_request <= 0:
            return None
        output = self._try(
            "api", f"repos/{repository}/pulls/{pull_request}/files", "--paginate", "--jq", ".[].filename | @json"
        )
        names = parse_strings(output) if output is not None else None
        return [name for name in names if name] if names is not None else None

    def get_writer(self, repository: str, login: str) -> WriterFacts:
        if not is_login(login) or not is_repository(repository):
            return WriterFacts(login or "", None, None)
        account_type = self._try("api", f"users/{login}", "--jq", ".type")
        permission = self._try("api", f"repos/{repository}/collaborators/{login}/permission", "--jq", ".permission")
        return WriterFacts(login, self._word(account_type), self._word(permission))

    def get_role_name(self, repository: str, login: str) -> str:
        if not is_login(login) or not is_repository(repository):
            return ""
        return (
            self._word(self._try("api", f"repos/{repository}/collaborators/{login}/permission", "--jq", ".role_name"))
            or ""
        )

    @staticmethod
    def _word(output: str | None) -> str | None:
        word = dotnet_trim(output) if output is not None else None
        if (
            not word
            or len(word.encode("utf-16-le", errors="surrogatepass")) // 2 > 100
            or any(ord(char) < 32 or 0x7F <= ord(char) <= 0x9F for char in word)
        ):
            return None
        return word
