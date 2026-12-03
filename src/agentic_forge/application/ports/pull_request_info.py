"""Pull request facts, from Ports/PullRequestInfo.cs:3-4."""

from dataclasses import dataclass


@dataclass(frozen=True)
class PullRequestInfo:
    """A pull request number and head commit."""

    number: int
    head_sha: str
