using System;

namespace AgenticForge.Application.Ports;

/// <summary>How long and how often to look for a dispatched agent run and wait for it (ADR-0018).</summary>
/// <param name="PollInterval">The pause between two looks.</param>
/// <param name="FindAttempts">How many looks to find the run before it counts as not started.</param>
/// <param name="Timeout">The longest the whole wait, finding included, may take.</param>
public sealed record AgentWait(TimeSpan PollInterval, int FindAttempts, TimeSpan Timeout);
