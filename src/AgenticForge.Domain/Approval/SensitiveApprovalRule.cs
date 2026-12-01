using System;
using System.Linq;

namespace AgenticForge.Domain.Approval;

/// <summary>
/// DR-016: sensitive paths need an admin or maintain approver. Fails closed when the paths cannot be read
/// (orchestrate.py:497-511).
/// </summary>
internal sealed class SensitiveApprovalRule : PlanApprovalRule
{
    protected override ApprovalDecision? Check(ApprovalFacts facts, ApprovalPolicy policy, PlanFacts plan)
    {
        if (!policy.SensitivePaths.IsConfigured)
        {
            return null;
        }

        if (plan.DeclaredPaths is null || facts.ChangedPaths is null)
        {
            return ApprovalDecision.Refused(ApprovalRefusal.PlanPathsUnreadable);
        }

        var hits = policy.SensitivePaths
            .Hits(plan.DeclaredPaths.Concat(facts.ChangedPaths))
            .Distinct(StringComparer.Ordinal)
            .OrderBy(path => path, StringComparer.Ordinal)
            .ToList();
        var approverMayApprove = IsAdminOrMaintain(facts.ApproverRole);
        return hits.Count > 0 && !approverMayApprove
            ? ApprovalDecision.Refused(ApprovalRefusal.SensitiveNeedsAdminOrMaintain, hits)
            : null;
    }

    private static bool IsAdminOrMaintain(string role) =>
        string.Equals(role.Trim(), "admin", StringComparison.Ordinal)
        || string.Equals(role.Trim(), "maintain", StringComparison.Ordinal);
}
