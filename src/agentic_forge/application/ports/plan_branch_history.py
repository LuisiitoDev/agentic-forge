"""Plan branch history reader port, from IPlanBranchHistory.cs:11-19."""

from typing import Protocol

from agentic_forge.application.ports.plan_branch_relation import PlanBranchRelation


class PlanBranchHistory(Protocol):
    """Reads whether a plan commit is an ancestor of a pull request head."""

    def get_relation(self, repository: str, plan_commit: str, head_sha: str) -> PlanBranchRelation | None: ...
