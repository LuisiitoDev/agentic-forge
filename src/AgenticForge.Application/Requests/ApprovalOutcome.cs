using AgenticForge.Domain.Approval;
using AgenticForge.Domain.Workflow;

namespace AgenticForge.Application.Requests;

/// <summary>
/// What <see cref="DecideApproval"/> decided. Nothing has been written when this is returned. <see cref="Policy"/> holds
/// the Domain policy's decision (the refusal and sensitive paths, or the next transition); the plan commit binding can turn
/// an accepted policy decision into a refusal, which <see cref="Binding"/> names.
/// </summary>
public sealed record ApprovalOutcome
{
    private ApprovalOutcome()
    {
    }

    /// <summary>Honoured, refused or ignored.</summary>
    public required ApprovalVerdict Verdict { get; init; }

    /// <summary>Why the event was ignored; <see cref="Reason.None"/> otherwise.</summary>
    public Reason IgnoredReason { get; init; } = Reason.None;

    /// <summary>The Domain policy's decision. Null when the event was ignored.</summary>
    public ApprovalDecision? Policy { get; init; }

    /// <summary>Set when the policy accepted and the plan commit binding refused.</summary>
    public PlanBindingRefusal? Binding { get; init; }

    /// <summary>The facts the policy was given; null when the event was ignored.</summary>
    public ApprovalFacts? Facts { get; init; }

    /// <summary>The policy's refusal, when the policy refused.</summary>
    public ApprovalRefusal? Refusal => Policy?.Refusal;

    /// <summary>True when the approval stands.</summary>
    public bool IsHonoured => Verdict == ApprovalVerdict.Honoured;

    /// <summary>True when `ready-for-dev` is to be removed (every refusal, by policy or by binding).</summary>
    public bool RemovesReadyForDev => Verdict == ApprovalVerdict.Refused;

    /// <summary>The next transition of an honoured approval: the Coder dispatch, or a block for no application tasks.</summary>
    public Transition? Next => IsHonoured ? Policy?.Next : null;

    internal static ApprovalOutcome Ignored(Reason reason) =>
        new() { Verdict = ApprovalVerdict.Ignored, IgnoredReason = reason };

    internal static ApprovalOutcome Decided(ApprovalDecision policy, ApprovalFacts facts, PlanBindingRefusal? binding) =>
        new()
        {
            Verdict = policy.IsApproved && binding is null ? ApprovalVerdict.Honoured : ApprovalVerdict.Refused,
            Policy = policy,
            Binding = binding,
            Facts = facts,
        };
}
