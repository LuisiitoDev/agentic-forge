using System.Collections.Generic;
using AgenticForge.Domain.Workflow;

namespace AgenticForge.Domain.Paths;

/// <summary>
/// Facts for the review gate, gathered by the Application. <paramref name="ChangedFiles"/> and
/// <paramref name="ApprovedPaths"/> are null when they cannot be read.
/// </summary>
public sealed record ReviewFacts(IReadOnlyList<string>? ChangedFiles, IReadOnlyList<string>? ApprovedPaths, string Issue, SensitivePaths Sensitive);

/// <summary>The decision and the files that caused a block (for the comment).</summary>
public sealed record ReviewDecision(Transition Next, IReadOnlyList<string> Files);

public static class ReviewGate
{
    /// <summary>
    /// start_review (orchestrate.py:430-456), in this order: the changed files; the approved plan's paths; the scope check
    /// (DR-023); the sensitive re-check (DR-024); then the Reviewer is dispatched to the plan PR (DR-025).
    /// </summary>
    public static ReviewDecision Evaluate(ReviewFacts facts)
    {
        if (facts.ChangedFiles is null)
        {
            return Blocked(Reason.FilesUnreadable, []);
        }

        if (facts.ApprovedPaths is null)
        {
            return Blocked(Reason.PlanUnreadable, []);
        }

        var outOfScope = PathScope.Of(facts.ApprovedPaths, facts.Issue).Violations(facts.ChangedFiles);
        if (outOfScope.Count > 0)
        {
            return Blocked(Reason.OutOfScope, outOfScope);
        }

        if (facts.Sensitive.IsConfigured)
        {
            var hidden = facts.Sensitive.Unapproved(facts.ChangedFiles, facts.ApprovedPaths);
            if (hidden.Count > 0)
            {
                return Blocked(Reason.UnapprovedSensitive, hidden);
            }
        }

        return new ReviewDecision(
            Transition.Send(Stage.Reviewer, ResultThread.PlanPullRequest, StateEffect.Keep),
            []);
    }

    private static ReviewDecision Blocked(Reason reason, IReadOnlyList<string> files) =>
        new(Transition.Block(reason), files);
}
