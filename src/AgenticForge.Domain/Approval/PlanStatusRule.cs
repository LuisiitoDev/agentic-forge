using AgenticForge.Domain.Workflow;

namespace AgenticForge.Domain.Approval;

/// <summary>DR-015: the Planner's trusted result must say ready for review (orchestrate.py:485-495).</summary>
internal sealed class PlanStatusRule : PlanApprovalRule
{
    protected override ApprovalDecision? Check(ApprovalFacts facts, ApprovalPolicy policy, PlanFacts plan) =>
        plan.Status == AgentStatus.ReadyForReview ? null : ApprovalDecision.Refused(ApprovalRefusal.PlanNotReadyForReview);
}
