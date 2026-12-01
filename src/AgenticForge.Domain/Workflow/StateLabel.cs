using System;
using System.Collections.Generic;
using System.Linq;

namespace AgenticForge.Domain.Workflow;

/// <summary>The request's state labels (orchestrate.py:53). At most one is on an issue after any transition (DR-011).</summary>
public enum StateLabel
{
    NeedsClarification,
    Planning,
    SpecReview,
    NeedsReview,
    Blocked,
}

public static class StateLabels
{
    /// <summary>The label names as GitHub shows them.</summary>
    public static string Name(StateLabel label) => label switch
    {
        StateLabel.NeedsClarification => "needs-clarification",
        StateLabel.Planning => "planning",
        StateLabel.SpecReview => "spec-review",
        StateLabel.NeedsReview => "needs-review",
        StateLabel.Blocked => "blocked",
        _ => throw new System.ArgumentOutOfRangeException(nameof(label), label, "unknown state label"),
    };

    /// <summary>The labels that make a request "in progress" for a new `forge` label (orchestrate.py:463). `blocked` is not one.</summary>
    public static readonly IReadOnlySet<StateLabel> InProgressAtStart = new HashSet<StateLabel>
    {
        StateLabel.NeedsClarification,
        StateLabel.Planning,
        StateLabel.SpecReview,
        StateLabel.NeedsReview,
    };

    /// <summary>The state labels on an issue after one effect (set_state, clear_state, orchestrate.py:296-305).</summary>
    public static IReadOnlySet<StateLabel> After(IReadOnlySet<StateLabel> present, StateEffect effect) => effect.Kind switch
    {
        StateEffectKind.Keep => present,
        StateEffectKind.Clear => new HashSet<StateLabel>(),
        StateEffectKind.Set => new HashSet<StateLabel> { effect.Label!.Value },
        StateEffectKind.Remove => present.Where(l => l != effect.Label).ToHashSet(),
        _ => present,
    };
}
