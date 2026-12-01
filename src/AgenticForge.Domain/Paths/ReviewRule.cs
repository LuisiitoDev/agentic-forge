using System.Collections.Generic;
using AgenticForge.Domain.Workflow;

namespace AgenticForge.Domain.Paths;

/// <summary>
/// One check of the review gate (Strategy). The base class refuses an unreadable input before any rule sees it, so a rule
/// always receives both lists non-null (orchestrate.py:430-456, the first two blocks).
/// </summary>
internal abstract class ReviewRule
{
    public ReviewDecision? Refusal(ReviewFacts facts)
    {
        if (facts.ChangedFiles is null)
        {
            return ReviewDecision.Blocked(Reason.FilesUnreadable, []);
        }

        if (facts.ApprovedPaths is null)
        {
            return ReviewDecision.Blocked(Reason.PlanUnreadable, []);
        }

        return Check(facts, facts.ChangedFiles, facts.ApprovedPaths);
    }

    /// <summary>The block this check gives, or null when it passes.</summary>
    protected abstract ReviewDecision? Check(
        ReviewFacts facts,
        IReadOnlyList<string> changedFiles,
        IReadOnlyList<string> approvedPaths);
}
