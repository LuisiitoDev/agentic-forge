using System;

namespace AgenticForge.Application.Ports;

/// <summary>What awaiting a dispatched agent run produced.</summary>
/// <param name="Status">How the wait ended.</param>
/// <param name="Conclusion">The run's conclusion (<c>success</c>, <c>failure</c> and so on) when completed, otherwise empty.</param>
/// <param name="StartedAt">When the run started, when completed and known; otherwise null.</param>
public sealed record AgentRunOutcome(AgentRunStatus Status, string Conclusion, DateTimeOffset? StartedAt);
