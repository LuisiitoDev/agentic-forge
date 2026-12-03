"""Facts for retry decisions from Workflow/RetryFacts.cs:5-9."""

from dataclasses import dataclass

from agentic_forge.domain.workflow.state_label import StateLabel
from agentic_forge.domain.workflow.trusted_result import TrustedResult


@dataclass(frozen=True)
class RetryFacts:
    """Current labels and trusted result facts, from RetryFacts.cs:5-9."""

    present_state_labels: frozenset[StateLabel]
    newest: TrustedResult | None
    plan_pr_exists: bool
    ready_for_dev_present: bool
