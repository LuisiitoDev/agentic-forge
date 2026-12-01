namespace AgenticForge.Domain.Approval;

/// <summary>
/// One check of an approval (Strategy). A check returns its refusal, or null to pass. The policy runs the checks in order
/// and the first refusal decides (orchestrate.py:470-535).
/// </summary>
internal abstract class ApprovalRule
{
    public abstract ApprovalDecision? Refusal(ApprovalFacts facts, ApprovalPolicy policy);
}
