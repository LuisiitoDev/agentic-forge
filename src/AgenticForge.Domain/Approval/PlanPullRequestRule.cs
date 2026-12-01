namespace AgenticForge.Domain.Approval;

/// <summary>DR-015: the plan PR must be open (orchestrate.py:485-487).</summary>
internal sealed class PlanPullRequestRule : ApprovalRule
{
    public override ApprovalDecision? Refusal(ApprovalFacts facts, ApprovalPolicy policy) =>
        facts.PlanPrOpen ? null : ApprovalDecision.Refused(ApprovalRefusal.NoPlanPullRequest);
}
