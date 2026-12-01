using System.Collections.Generic;
using AgenticForge.Domain.Workflow;

namespace AgenticForge.Domain.Paths;

/// <summary>DR-024: a changed sensitive file must also be in the approved plan.</summary>
internal sealed class SensitiveReviewRule : ReviewRule
{
    protected override ReviewDecision? Check(ReviewFacts facts, IReadOnlyList<string> changedFiles, IReadOnlyList<string> approvedPaths)
    {
        if (!facts.Sensitive.IsConfigured)
        {
            return null;
        }

        var hidden = facts.Sensitive.Unapproved(changedFiles, approvedPaths);
        return hidden.Count > 0 ? ReviewDecision.Blocked(Reason.UnapprovedSensitive, hidden) : null;
    }
}
