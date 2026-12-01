using System.Collections.Generic;
using AgenticForge.Domain.Workflow;

namespace AgenticForge.Domain.Approval;

public enum ApprovalRefusal
{
    NotAwaitingApproval,
    RequesterUnknown,
    SelfApproval,
    NoPlanPullRequest,
    NoPlannerResult,
    PlanNotReadyForReview,
    PlanPathsUnreadable,
    SensitiveNeedsAdminOrMaintain,
    NoDeclaredPaths,
    InfrastructureTasks,
}

/// <summary>
/// The result of an approval. A refusal removes `ready-for-dev` and posts the refusal (DR-010). An acceptance carries the
/// next transition: the Coder dispatch, or a block when the plan has no application tasks (DR-019).
/// <paramref name="SensitivePaths"/> lists the sensitive paths that made a refusal (DR-016), empty otherwise.
/// </summary>
public sealed record ApprovalDecision
{
    public ApprovalRefusal? Refusal { get; init; }

    public IReadOnlyList<string> SensitivePaths { get; init; } = [];

    public Workflow.Transition? Next { get; init; }

    public bool IsApproved => Refusal is null;

    public bool RemovesReadyForDev => Refusal is not null;

    public static ApprovalDecision Refused(ApprovalRefusal refusal, IReadOnlyList<string>? sensitivePaths = null) =>
        new() { Refusal = refusal, SensitivePaths = sensitivePaths ?? [] };

    public static ApprovalDecision Accepted(Workflow.Transition next) => new() { Next = next };
}
