namespace AgenticForge.Domain.Approval;

/// <summary>Only a request awaiting approval can be approved (orchestrate.py:471-473).</summary>
internal sealed class NotAwaitingApprovalRule : ApprovalRule
{
    public override ApprovalDecision? Refusal(ApprovalFacts facts, ApprovalPolicy policy) =>
        facts.SpecReviewPresent ? null : ApprovalDecision.Refused(ApprovalRefusal.NotAwaitingApproval);
}
