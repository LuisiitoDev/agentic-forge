using System;

namespace AgenticForge.Application.Ports;

/// <summary>What awaiting a dispatched agent run produced.</summary>
/// <param name="Status">How the wait ended.</param>
/// <param name="Conclusion">The run's conclusion (<c>success</c>, <c>failure</c> and so on) when completed, otherwise empty.</param>
/// <param name="StartedAt">When the run started, when completed and known; otherwise null.</param>
/// <param name="RunId">The id of the run that was found, so a caller can read it again; null when no run was found (<see cref="AgentRunStatus.NotStarted"/>).</param>
public sealed record AgentRunOutcome(AgentRunStatus Status, string Conclusion, DateTimeOffset? StartedAt, long? RunId);
