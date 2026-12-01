namespace AgenticForge.Domain.Workflow;

/// <summary>Where a dispatched agent posts its result: the request issue, or the plan pull request once it exists.</summary>
public enum ResultThread
{
    Issue,
    PlanPullRequest,
}

