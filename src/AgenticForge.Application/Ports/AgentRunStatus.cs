namespace AgenticForge.Application.Ports;

/// <summary>How the wait for a dispatched agent run ended.</summary>
public enum AgentRunStatus
{
    /// <summary>The run completed; its conclusion is in the outcome.</summary>
    Completed,

    /// <summary>No run of the dispatch appeared within the attempts allowed.</summary>
    NotStarted,

    /// <summary>The run appeared but did not complete within the timeout.</summary>
    TimedOut,
}
