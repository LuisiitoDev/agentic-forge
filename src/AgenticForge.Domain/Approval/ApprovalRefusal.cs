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

