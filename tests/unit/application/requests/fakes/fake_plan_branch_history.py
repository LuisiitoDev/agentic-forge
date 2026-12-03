"""Plan history fake mirroring Requests/FakePlanBranchHistory.cs:9-22."""

from agentic_forge.application.ports.plan_branch_relation import PlanBranchRelation


class FakePlanBranchHistory:
    """Returns one configured relation and records every query."""

    def __init__(self) -> None:
        self.relation: PlanBranchRelation | None = None
        self.queries: list[tuple[str, str, str]] = []

    def get_relation(self, repository: str, plan_commit: str, head_sha: str) -> PlanBranchRelation | None:
        self.queries.append((repository, plan_commit, head_sha))
        return self.relation
