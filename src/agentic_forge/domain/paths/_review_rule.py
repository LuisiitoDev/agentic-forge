"""Base review rule, from Paths/ReviewRule.cs:10-31."""

from abc import ABC, abstractmethod

from agentic_forge.domain.paths.review_decision import ReviewDecision, blocked
from agentic_forge.domain.paths.review_facts import ReviewFacts
from agentic_forge.domain.workflow.reason import Reason


class _ReviewRule(ABC):
    """Refuse unreadable inputs before asking a concrete rule to check paths."""

    def refusal(self, facts: ReviewFacts) -> ReviewDecision | None:
        """Apply base null checks before concrete checks, per ReviewRule.cs:13-26."""
        if facts.changed_files is None:
            return blocked(Reason.FILES_UNREADABLE, ())
        if facts.approved_paths is None:
            return blocked(Reason.PLAN_UNREADABLE, ())
        return self.check(facts, facts.changed_files, facts.approved_paths)

    @abstractmethod
    def check(
        self, facts: ReviewFacts, changed_files: tuple[str, ...], approved_paths: tuple[str, ...]
    ) -> ReviewDecision | None:
        """Return this rule's refusal, if any."""
