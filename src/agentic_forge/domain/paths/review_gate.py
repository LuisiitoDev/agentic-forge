"""Ordered review gate, from Paths/ReviewGate.cs:8-24."""

from agentic_forge.domain.paths._review_rule import _ReviewRule
from agentic_forge.domain.paths._scope_review_rule import _ScopeReviewRule
from agentic_forge.domain.paths._sensitive_review_rule import _SensitiveReviewRule
from agentic_forge.domain.paths.review_decision import ReviewDecision
from agentic_forge.domain.paths.review_facts import ReviewFacts
from agentic_forge.domain.workflow.result_thread import ResultThread
from agentic_forge.domain.workflow.stage import Stage
from agentic_forge.domain.workflow.state_effect import StateEffect
from agentic_forge.domain.workflow.transition import Transition

_RULES: tuple[_ReviewRule, ...] = (_ScopeReviewRule(), _SensitiveReviewRule())


def evaluate(facts: ReviewFacts) -> ReviewDecision:
    """Return first rule refusal or Reviewer dispatch, per ReviewGate.cs:13-24."""
    for rule in _RULES:
        refusal = rule.refusal(facts)
        if refusal is not None:
            return refusal
    return ReviewDecision(Transition.send(Stage.REVIEWER, ResultThread.PLAN_PULL_REQUEST, StateEffect.keep()), ())
