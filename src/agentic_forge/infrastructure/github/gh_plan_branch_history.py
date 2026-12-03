"""Read compare history, following GhPlanBranchHistory.cs:17-151."""

from agentic_forge.application.ports.plan_branch_history import PlanBranchHistory
from agentic_forge.application.ports.plan_branch_relation import PlanBranchRelation
from agentic_forge.infrastructure.github.gh_inputs import is_repository, is_sha
from agentic_forge.infrastructure.github.gh_json import parse_values, text
from agentic_forge.infrastructure.github.gh_runner import GhRunner

ENGINE_EMAIL = "forge-agent@users.noreply.github.com"
_PROJECTION = (
    "{status: .status, ahead_by: .ahead_by, total_commits: .total_commits, merge_base: .merge_base_commit.sha, "
    "commits: [.commits[] | {sha: .sha, author: .commit.author.email, committer: .commit.committer.email}]}"
)


class GhPlanBranchHistory(PlanBranchHistory):
    """Synchronous branch history reader, from GhPlanBranchHistory.cs:17-151."""

    engine_email = ENGINE_EMAIL

    def __init__(self, runner: GhRunner) -> None:
        if runner is None:
            raise TypeError("runner")
        self._runner = runner

    def get_relation(self, repository: str, plan_commit: str, head_sha: str) -> PlanBranchRelation | None:
        if not is_repository(repository) or not self._is_commit(plan_commit) or not self._is_commit(head_sha):
            return None
        try:
            result = self._runner.run(
                (
                    "api",
                    f"repos/{repository}/compare/{plan_commit}...{head_sha}?per_page=100",
                    "--paginate",
                    "--jq",
                    _PROJECTION,
                )
            )
        except InterruptedError:
            raise
        except Exception:
            return None
        return self._parse(result.stdout, plan_commit) if result.succeeded else None

    @staticmethod
    def _is_commit(value: str | None) -> bool:
        return value is not None and len(value) == 40 and is_sha(value)

    @classmethod
    def _parse(cls, output: str, plan_commit: str) -> PlanBranchRelation | None:
        pages = parse_values(output)
        if not pages:
            return None
        first: tuple[str, str | None, int, int] | None = None
        seen, only_engine = 0, True
        for page in pages:
            if not isinstance(page, dict):
                return None
            ahead, total, status = page.get("ahead_by"), page.get("total_commits"), text(page, "status")
            commits, base = page.get("commits"), text(page, "merge_base")
            if (
                type(ahead) is not int
                or type(total) is not int
                or not 0 <= ahead < 2**63
                or not 0 <= total < 2**63
                or status is None
                or not isinstance(commits, list)
            ):
                return None
            current = (status, base, ahead, total)
            if first is None:
                first = current
            elif first != current:
                return None
            for commit in commits:
                if not isinstance(commit, dict) or not cls._is_commit(text(commit, "sha")):
                    return None
                seen += 1
                only_engine = (
                    only_engine and text(commit, "author") == ENGINE_EMAIL and text(commit, "committer") == ENGINE_EMAIL
                )
        assert first is not None
        status, base, ahead, total = first
        if status in ("diverged", "behind"):
            return PlanBranchRelation(False, False)
        if (
            status in ("ahead", "identical")
            and base == plan_commit
            and ahead <= 1000
            and seen == ahead
            and total >= ahead
        ):
            return PlanBranchRelation(True, only_engine)
        return None
