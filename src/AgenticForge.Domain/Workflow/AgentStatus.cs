namespace AgenticForge.Domain.Workflow;

/// <summary>The status an agent reports in its result. Anything not listed is <see cref="Unknown"/>, which fails closed.</summary>
public enum AgentStatus
{
    Unknown,
    Complete,
    ReadyForReview,
    Pass,
    ChangesRequested,
    NeedsClarification,
    Blocked,
}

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
