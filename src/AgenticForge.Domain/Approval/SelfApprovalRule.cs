using System;

namespace AgenticForge.Domain.Approval;

/// <summary>DR-014: two people per change, unless the engine allows self-approval (orchestrate.py:476-483).</summary>
internal sealed class SelfApprovalRule : ApprovalRule
{
    public override ApprovalDecision? Refusal(ApprovalFacts facts, ApprovalPolicy policy)
    {
        if (policy.AllowSelfApproval)
        {
            return null;
        }

        if (string.IsNullOrEmpty(facts.Requester))
        {
            return ApprovalDecision.Refused(ApprovalRefusal.RequesterUnknown);
        }

        var sameAccount = string.Equals(facts.Requester.ToLowerInvariant(), facts.Sender.ToLowerInvariant(), StringComparison.Ordinal);
        return sameAccount ? ApprovalDecision.Refused(ApprovalRefusal.SelfApproval) : null;
    }
}
