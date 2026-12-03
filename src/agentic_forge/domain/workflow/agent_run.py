"""Facts about a completed agent run, from Workflow/AgentRun.cs:5-7."""

from dataclasses import dataclass

from agentic_forge.domain.workflow.stage import Stage
from agentic_forge.domain.workflow.trusted_result import TrustedResult


@dataclass(frozen=True)
class AgentRun:
    """Run conclusion, result, start time, and plan PR fact, from AgentRun.cs:5-7."""

    conclusion: str
    stage: Stage
    latest: TrustedResult | None
    run_started_at: str
    plan_pr_exists: bool
