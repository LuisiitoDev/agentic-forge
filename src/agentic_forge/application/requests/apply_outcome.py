"""Apply outcome data from Requests/ApplyOutcome.cs:11-35."""

from dataclasses import dataclass, field

from agentic_forge.application.ports.agent_dispatch import AgentDispatch
from agentic_forge.application.ports.agent_run_outcome import AgentRunOutcome
from agentic_forge.application.ports.agent_run_status import AgentRunStatus
from agentic_forge.application.requests.apply_kind import ApplyKind
from agentic_forge.domain.workflow.reason import Reason


@dataclass(frozen=True)
class ApplyOutcome:
    """What an apply call changed and returned, per ApplyOutcome.cs:11-35."""

    kind: ApplyKind
    reason: Reason = Reason.NONE
    run_failure: AgentRunStatus | None = None
    labels_added: tuple[str, ...] = field(default_factory=tuple)
    labels_removed: tuple[str, ...] = field(default_factory=tuple)
    comment_posted: bool = False
    comment_already_present: bool = False
    dispatch: AgentDispatch | None = None
    run: AgentRunOutcome | None = None

    @property
    def is_success(self) -> bool:
        """Every result except Blocked succeeds, per ApplyOutcome.cs:38."""

        return self.kind is not ApplyKind.BLOCKED
