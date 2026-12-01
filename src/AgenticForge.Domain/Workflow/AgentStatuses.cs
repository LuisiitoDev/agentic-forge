namespace AgenticForge.Domain.Workflow;

public static class AgentStatuses
{
    /// <summary>Exact match, as the orchestrator compares `result_status` (orchestrate.py:139-140, 493, 609-622).</summary>
    public static AgentStatus Parse(string? text) => text switch
    {
        "complete" => AgentStatus.Complete,
        "ready-for-review" => AgentStatus.ReadyForReview,
        "pass" => AgentStatus.Pass,
        "changes-requested" => AgentStatus.ChangesRequested,
        "needs-clarification" => AgentStatus.NeedsClarification,
        "blocked" => AgentStatus.Blocked,
        _ => AgentStatus.Unknown,
    };
}

