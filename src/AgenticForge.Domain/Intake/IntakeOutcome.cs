namespace AgenticForge.Domain.Intake;

/// <summary>What the intake does with an event.</summary>
public enum IntakeOutcome
{
    /// <summary>Nothing is dispatched.</summary>
    Ignore,

    /// <summary>The event is forwarded to the engine.</summary>
    Dispatch,
}
