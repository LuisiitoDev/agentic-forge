namespace AgenticForge.Domain.Approval;

/// <summary>
/// A check that needs the Planner's trusted result. The base class refuses a missing result, so a plan check always
/// receives the plan. The first plan check reports the missing result; the policy puts <see cref="PlanStatusRule"/> first,
/// so the refusal is reported in the order of approve() (DR-015).
/// </summary>
internal abstract class PlanApprovalRule : ApprovalRule
{
    public sealed override ApprovalDecision? Refusal(ApprovalFacts facts, ApprovalPolicy policy) =>
        facts.Plan is null
            ? ApprovalDecision.Refused(ApprovalRefusal.NoPlannerResult)
            : Check(facts, policy, facts.Plan);

    protected abstract ApprovalDecision? Check(ApprovalFacts facts, ApprovalPolicy policy, PlanFacts plan);
}
