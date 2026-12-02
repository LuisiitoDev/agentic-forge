using AgenticForge.Domain.Workflow;

namespace AgenticForge.Application.Requests;

/// <summary>
/// What <see cref="DecideHumanEvent"/> decided. Nothing has been written when this is returned: the caller removes
/// <see cref="ConsumedLabel"/> and performs <see cref="Next"/>.
/// </summary>
public sealed record HumanEventOutcome
{
    private HumanEventOutcome()
    {
    }

    /// <summary>Ignored, decided, or left to another use case.</summary>
    public required HumanEventVerdict Verdict { get; init; }

    /// <summary>The route the Domain gate chose; <see cref="HumanRoute.Ignored"/> when the gate refused the event.</summary>
    public HumanRoute Route { get; init; } = HumanRoute.Ignored;

    /// <summary>Why the event was ignored (the gate's or the request's reason); <see cref="Workflow.Reason.None"/> otherwise.</summary>
    public Reason IgnoredReason { get; init; } = Reason.None;

    /// <summary>The signal label the caller removes first (`clarified`), even when the resume is ignored; null for others.</summary>
    public string? ConsumedLabel { get; init; }

    /// <summary>The Domain transition (the BA or Planner dispatch). Null unless the event was decided.</summary>
    public Transition? Next { get; init; }

    /// <summary>True when nothing is to be done for the event.</summary>
    public bool IsIgnored => Verdict == HumanEventVerdict.Ignored;

    internal static HumanEventOutcome Ignored(HumanRoute route, Reason reason, string? consumed = null) =>
        new() { Verdict = HumanEventVerdict.Ignored, Route = route, IgnoredReason = reason, ConsumedLabel = consumed };

    internal static HumanEventOutcome OtherRoute(HumanRoute route, string? consumed) =>
        new() { Verdict = HumanEventVerdict.OtherRoute, Route = route, ConsumedLabel = consumed };

    internal static HumanEventOutcome FromTransition(HumanRoute route, string? consumed, Transition transition) =>
        transition.Outcome == Outcome.Ignored
            ? Ignored(route, transition.Reason, consumed)
            : new HumanEventOutcome { Verdict = HumanEventVerdict.Decided, Route = route, ConsumedLabel = consumed, Next = transition };
}
