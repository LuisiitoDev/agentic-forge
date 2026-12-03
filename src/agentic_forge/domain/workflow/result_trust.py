"""Result comment trust rules from Workflow/ResultTrust.cs:8-57."""

from collections.abc import Iterable

from agentic_forge.domain.text import ordinal_key
from agentic_forge.domain.workflow.agent_statuses import parse
from agentic_forge.domain.workflow.result_comment import ResultComment
from agentic_forge.domain.workflow.stage import Stage
from agentic_forge.domain.workflow.trusted_result import TrustedResult

_HEADINGS: tuple[tuple[str, Stage], ...] = (
    ("## BA result:", Stage.BA),
    ("## Planner result:", Stage.PLANNER),
    ("## Coder result:", Stage.CODER),
    ("## Reviewer result:", Stage.REVIEWER),
)


def stage_of(body: str | None) -> Stage | None:
    """Return the stage with an exact heading prefix, as ResultTrust.cs:18-30 specifies."""
    for heading, stage in _HEADINGS:
        if body is not None and body.startswith(heading):
            return stage
    return None


def trusted(comments: Iterable[ResultComment], bot_login: str) -> list[TrustedResult]:
    """Return trusted results oldest first with stable ties, per ResultTrust.cs:34-47."""
    results = [
        TrustedResult(stage, comment.created_at, parse(comment.status))
        for comment in comments
        if comment.author is not None and comment.author == bot_login and (stage := stage_of(comment.body)) is not None
    ]
    return sorted(results, key=lambda result: ordinal_key(result.created_at))


def latest(comments: Iterable[ResultComment], bot_login: str, stage: Stage | None = None) -> TrustedResult | None:
    """Return newest trusted result, optionally for one stage, per ResultTrust.cs:49-55."""
    matching = [result for result in trusted(comments, bot_login) if stage is None or result.stage is stage]
    return matching[-1] if matching else None
