using System.Collections.Generic;
using AgenticForge.Domain.Workflow;

namespace AgenticForge.Domain.Approval;

/// <summary>
/// Facts for an approval, gathered by the Application. <paramref name="Requester"/> is empty when unknown.
/// <paramref name="ChangedPaths"/> is the plan PR's changed files, null when they cannot be listed.
/// <paramref name="ApproverRole"/> is the sender's role_name, empty when unknown (DR-016).
/// </summary>
public sealed record ApprovalFacts(
    string Sender,
    bool SpecReviewPresent,
    string Requester,
    bool PlanPrOpen,
    PlanFacts? Plan,
    IReadOnlyList<string>? ChangedPaths,
    string ApproverRole);

