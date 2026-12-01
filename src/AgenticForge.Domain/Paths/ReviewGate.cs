using System.Collections.Generic;
using System.Linq;
using AgenticForge.Domain.Workflow;

namespace AgenticForge.Domain.Paths;

public static class ReviewGate
{
    /// <summary>
    /// The checks, in the order of start_review (orchestrate.py:430-456): the scope check (DR-023), then the sensitive
    /// re-check (DR-024). The base class refuses unreadable input first.
    /// </summary>
    private static readonly ReviewRule[] Rules = [new ScopeReviewRule(), new SensitiveReviewRule()];

    /// <summary>
    /// start_review (orchestrate.py:430-456). The first check that refuses decides; when none does, the Reviewer is
    /// dispatched to the plan PR (DR-025).
    /// </summary>
    public static ReviewDecision Evaluate(ReviewFacts facts) =>
        Rules.Select(rule => rule.Refusal(facts))
            .FirstOrDefault(refusal => refusal is not null)
        ?? new ReviewDecision(Transition.Send(Stage.Reviewer, ResultThread.PlanPullRequest, StateEffect.Keep), []);
}
