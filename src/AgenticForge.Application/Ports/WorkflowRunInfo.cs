namespace AgenticForge.Application.Ports;

/// <summary>
/// A workflow run of an agent as the engine repository reports it. <paramref name="Status"/> is the run status
/// (<c>completed</c> when it has finished); <paramref name="Conclusion"/> and <paramref name="RunStartedAt"/> (ISO 8601 UTC)
/// are null when GitHub gives none. Untrusted data until the use case has checked it.
/// </summary>
public sealed record WorkflowRunInfo(long Id, string Status, string? Conclusion, string? RunStartedAt);
