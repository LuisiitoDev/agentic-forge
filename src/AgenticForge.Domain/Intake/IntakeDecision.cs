namespace AgenticForge.Domain.Intake;

/// <summary>The answer of the intake: a payload to dispatch, or a reason to ignore.</summary>
public sealed record IntakeDecision
{
    private IntakeDecision(IntakeOutcome outcome, IntakeIgnoreReason reason, DispatchPayload? payload)
    {
        Outcome = outcome;
        Reason = reason;
        Payload = payload;
    }

    /// <summary>Dispatch or ignore.</summary>
    public IntakeOutcome Outcome { get; }

    /// <summary>The reason when ignored, otherwise <see cref="IntakeIgnoreReason.None"/>.</summary>
    public IntakeIgnoreReason Reason { get; }

    /// <summary>The payload when dispatched, otherwise null.</summary>
    public DispatchPayload? Payload { get; }

    /// <summary>A dispatch of the payload.</summary>
    public static IntakeDecision Dispatch(DispatchPayload payload) => new(IntakeOutcome.Dispatch, IntakeIgnoreReason.None, payload);

    /// <summary>An ignore for the reason.</summary>
    public static IntakeDecision Ignore(IntakeIgnoreReason reason) => new(IntakeOutcome.Ignore, reason, null);
}
