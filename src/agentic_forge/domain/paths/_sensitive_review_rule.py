"""Sensitive path review rule, from Paths/SensitiveReviewRule.cs:7-15."""

from agentic_forge.domain.paths._review_rule import _ReviewRule
from agentic_forge.domain.paths.review_decision import ReviewDecision, blocked
from agentic_forge.domain.paths.review_facts import ReviewFacts
from agentic_forge.domain.workflow.reason import Reason


class _SensitiveReviewRule(_ReviewRule):
    """Require changed sensitive files to be covered by declared sensitive paths."""

    def check(
        self, facts: ReviewFacts, changed_files: tuple[str, ...], approved_paths: tuple[str, ...]
    ) -> ReviewDecision | None:
        """Return uncovered sensitive paths in input order, per SensitiveReviewRule.cs:9-14."""
        if not facts.sensitive.is_configured:
            return None
        hidden = facts.sensitive.unapproved(changed_files, approved_paths)
        return blocked(Reason.UNAPPROVED_SENSITIVE, tuple(hidden)) if hidden else None
