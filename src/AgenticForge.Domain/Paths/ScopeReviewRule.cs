using System.Collections.Generic;
using AgenticForge.Domain.Workflow;

namespace AgenticForge.Domain.Paths;

/// <summary>DR-023: every changed file is inside an approved path.</summary>
internal sealed class ScopeReviewRule : ReviewRule
{
    protected override ReviewDecision? Check(ReviewFacts facts, IReadOnlyList<string> changedFiles, IReadOnlyList<string> approvedPaths)
    {
        var outOfScope = PathScope.Of(approvedPaths, facts.Issue).Violations(changedFiles);
        return outOfScope.Count > 0 ? ReviewDecision.Blocked(Reason.OutOfScope, outOfScope) : null;
    }
}
