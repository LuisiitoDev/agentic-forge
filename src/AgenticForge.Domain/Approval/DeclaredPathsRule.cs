using System.Linq;

namespace AgenticForge.Domain.Approval;

/// <summary>DR-017: the Coder's whole scope is the declared paths; none usable means no approval (orchestrate.py:513-522).</summary>
internal sealed class DeclaredPathsRule : PlanApprovalRule
{
    protected override ApprovalDecision? Check(ApprovalFacts facts, ApprovalPolicy policy, PlanFacts plan) =>
        (plan.DeclaredPaths ?? []).Any(path => path.Trim().Length > 0)
            ? null
            : ApprovalDecision.Refused(ApprovalRefusal.NoDeclaredPaths);
}
