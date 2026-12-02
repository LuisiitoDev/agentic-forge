using System.Collections.Generic;
using AgenticForge.Application.Ports;
using AgenticForge.Domain.Workflow;

namespace AgenticForge.Application.Requests;

/// <summary>What <see cref="ApplyTransition"/> did: the kind, the labels it changed, the comment, the dispatch and the run.</summary>
public sealed record ApplyOutcome
{
    /// <summary>What was done.</summary>
    public required ApplyKind Kind { get; init; }

    /// <summary>Why the request was ignored or blocked; <see cref="Workflow.Reason.None"/> otherwise.</summary>
    public Reason Reason { get; init; } = Reason.None;

    /// <summary>Set when the block came from the agent run, not from a decision: it never started or never completed.</summary>
    public AgentRunStatus? RunFailure { get; init; }

    /// <summary>The labels this call added, in order.</summary>
    public IReadOnlyList<string> LabelsAdded { get; init; } = [];

    /// <summary>The labels this call removed, in order.</summary>
    public IReadOnlyList<string> LabelsRemoved { get; init; } = [];

    /// <summary>True when this call posted the explanatory comment.</summary>
    public bool CommentPosted { get; init; }

    /// <summary>True when the comment was due but an identical one of the engine was already there.</summary>
    public bool CommentAlreadyPresent { get; init; }

    /// <summary>The agent run this call started; null when none was started.</summary>
    public AgentDispatch? Dispatch { get; init; }

    /// <summary>The completed run's outcome, for the decision that follows; null unless <see cref="ApplyKind.Dispatched"/>.</summary>
    public AgentRunOutcome? Run { get; init; }

    /// <summary>True for every kind but <see cref="ApplyKind.Blocked"/>.</summary>
    public bool IsSuccess => Kind != ApplyKind.Blocked;
}
