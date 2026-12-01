using System;
using AgenticForge.Domain.Approval;

namespace AgenticForge.Domain.Workflow;

/// <summary>
/// The route of a human label event. <paramref name="ConsumedLabel"/> is the signal label Application removes first
/// (`clarified` and `retry` are signals, not states: orchestrate.py:641-646).
/// </summary>
public sealed record HumanDecision(HumanRoute Route, Reason Reason, string? ConsumedLabel);

