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

