"""First-line plan commit binding, from Requests/PlanCommitClaim.cs:8-61."""

import re
from dataclasses import dataclass

from agentic_forge.domain.text import dotnet_trim

_PREFIX = "Plan commit:"
_LINE = re.compile(r"^Plan commit: ([0-9a-fA-F]{40})$")


@dataclass(frozen=True)
class PlanCommitClaim:
    """Presence and optional SHA of the claim in a trusted Planner result."""

    is_present: bool
    sha: str | None

    @property
    def is_malformed(self) -> bool:
        """Whether a present claim has no valid SHA, per PlanCommitClaim.cs:31."""
        return self.is_present and self.sha is None


ABSENT = PlanCommitClaim(False, None)


def read(body: str) -> PlanCommitClaim:
    """Read only the first non-blank line after the heading, per PlanCommitClaim.cs:36-54."""
    for line in body.split("\n")[1:]:
        line = line.rstrip("\r")  # TrimEnd('\r') removes every trailing CR
        if not dotnet_trim(line):
            continue
        if not line.startswith(_PREFIX):
            return ABSENT
        match = _LINE.fullmatch(line)
        return PlanCommitClaim(True, match.group(1) if match is not None else None)
    return ABSENT


def matches(claim: PlanCommitClaim, head_sha: str) -> bool:
    """Compare a present SHA without case, per PlanCommitClaim.cs:58."""
    return claim.sha is not None and claim.sha.lower() == head_sha.lower()
