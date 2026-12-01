using System;
using AgenticForge.Domain.Approval;

namespace AgenticForge.Domain.Workflow;

public enum HumanRoute
{
    Ignored,
    StartRequest,
    Approve,
    Resume,
    Retry,
}

/// <summary>
/// The route of a human label event. <paramref name="ConsumedLabel"/> is the signal label Application removes first
/// (`clarified` and `retry` are signals, not states: orchestrate.py:641-646).
/// </summary>
public sealed record HumanDecision(HumanRoute Route, Reason Reason, string? ConsumedLabel);

public static class HumanEventGate
{
    /// <summary>
    /// handle_human (orchestrate.py:624-650), in this order: only `issues/labeled` for the four labels; the label event
    /// is confirmed by the issue's own events (ADR-0031, 556-567); the sender is an authorised human writer (DR-013).
    /// </summary>
    public static HumanDecision Evaluate(string eventAction, string label, bool labelConfirmed, WriterFacts sender)
    {
        if (!string.Equals(eventAction, "issues/labeled", StringComparison.Ordinal)
            || label is not ("forge" or "ready-for-dev" or "clarified" or "retry"))
        {
            return new HumanDecision(HumanRoute.Ignored, Reason.NotAHumanEvent, null);
        }

        if (!labelConfirmed)
        {
            return new HumanDecision(HumanRoute.Ignored, Reason.LabelNotConfirmed, null);
        }

        if (!HumanWriter.IsAuthorised(sender))
        {
            return new HumanDecision(HumanRoute.Ignored, Reason.SenderNotAuthorised, null);
        }

        return label switch
        {
            "forge" => new HumanDecision(HumanRoute.StartRequest, Reason.None, null),
            "ready-for-dev" => new HumanDecision(HumanRoute.Approve, Reason.None, null),
            "clarified" => new HumanDecision(HumanRoute.Resume, Reason.None, "clarified"),
            _ => new HumanDecision(HumanRoute.Retry, Reason.None, "retry"),
        };
    }
}
