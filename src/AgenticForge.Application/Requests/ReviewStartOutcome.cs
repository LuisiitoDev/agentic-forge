using System.Collections.Generic;
using AgenticForge.Domain.Paths;
using AgenticForge.Domain.Workflow;

namespace AgenticForge.Application.Requests;

/// <summary>
/// What <see cref="DecideReviewStart"/> decided. Nothing has been written when this is returned. <see cref="Gate"/> holds
/// the Domain review gate's decision (the block and the files that caused it, or the Reviewer dispatch); the plan commit
/// binding can turn an allowed gate decision into a refusal, which <see cref="Binding"/> names.
/// </summary>
public sealed record ReviewStartOutcome
{
    private ReviewStartOutcome()
    {
    }

    /// <summary>Allowed or blocked.</summary>
    public required ReviewStartVerdict Verdict { get; init; }

    /// <summary>The Domain review gate's decision. Null when there is no plan pull request to review.</summary>
    public ReviewDecision? Gate { get; init; }

    /// <summary>Why the request is blocked when there is no plan pull request; <see cref="Reason.None"/> otherwise.</summary>
    public Reason NoPlanReason { get; init; } = Reason.None;

    /// <summary>Set when the gate allowed and the plan commit binding refused.</summary>
    public PlanBindingRefusal? Binding { get; init; }

    /// <summary>The facts the gate was given; null when there is no plan pull request.</summary>
    public ReviewFacts? Facts { get; init; }

    /// <summary>True when the Reviewer may start.</summary>
    public bool IsAllowed => Verdict == ReviewStartVerdict.Allowed;

    /// <summary>The reason the orchestrator gives for a block by the gate (or the missing plan pull request); none otherwise.</summary>
    public Reason Reason => Gate?.Next.Reason ?? NoPlanReason;

    /// <summary>The files that caused a block, for the comment. Empty when none.</summary>
    public IReadOnlyList<string> Files => Gate?.Files ?? [];

    /// <summary>The transition to apply: the Reviewer dispatch, or the block. Null when only the plan binding refused.</summary>
    public Transition? Next => Binding is null ? Gate?.Next ?? Transition.Block(NoPlanReason) : null;

    internal static ReviewStartOutcome NoPlanPullRequest() =>
        new() { Verdict = ReviewStartVerdict.Blocked, NoPlanReason = Reason.NoPlanPullRequestForReview };

    internal static ReviewStartOutcome Decided(ReviewDecision gate, ReviewFacts facts, PlanBindingRefusal? binding) =>
        new()
        {
            Verdict = gate.Next.Outcome == Outcome.Dispatch && binding is null ? ReviewStartVerdict.Allowed : ReviewStartVerdict.Blocked,
            Gate = gate,
            Binding = binding,
            Facts = facts,
        };
}
