"""Approved path scope review rule, from Paths/ScopeReviewRule.cs:7-13."""

from agentic_forge.domain.paths._review_rule import _ReviewRule
from agentic_forge.domain.paths.path_scope import PathScope
from agentic_forge.domain.paths.review_decision import ReviewDecision, blocked
from agentic_forge.domain.paths.review_facts import ReviewFacts
from agentic_forge.domain.workflow.reason import Reason


class _ScopeReviewRule(_ReviewRule):
    """Require every changed file to be in an approved path or the request folder."""

    def check(
        self, facts: ReviewFacts, changed_files: tuple[str, ...], approved_paths: tuple[str, ...]
    ) -> ReviewDecision | None:
        """Return ordered out-of-scope paths, per ScopeReviewRule.cs:9-12."""
        violations = PathScope.of(approved_paths, facts.issue).violations(changed_files)
        return blocked(Reason.OUT_OF_SCOPE, tuple(violations)) if violations else None
