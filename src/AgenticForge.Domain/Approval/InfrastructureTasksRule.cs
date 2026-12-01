namespace AgenticForge.Domain.Approval;

/// <summary>DR-018: infrastructure tasks refuse approval (orchestrate.py:524-530).</summary>
internal sealed class InfrastructureTasksRule : PlanApprovalRule
{
    protected override ApprovalDecision? Check(ApprovalFacts facts, ApprovalPolicy policy, PlanFacts plan) =>
        TaskCount.IsPositive(plan.InfraTasks) ? ApprovalDecision.Refused(ApprovalRefusal.InfrastructureTasks) : null;
}
