"""Plan branch relation facts, from Ports/PlanBranchRelation.cs:3-10."""

from dataclasses import dataclass


@dataclass(frozen=True)
class PlanBranchRelation:
    """Whether a plan commit is an ancestor and later commits are engine-only."""

    plan_commit_is_ancestor: bool
    only_engine_commits_since: bool
