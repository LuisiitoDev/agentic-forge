namespace AgenticForge.Application.Intake;

/// <summary>The fields of a dispatch to the engine, in the order intake.cs writes them.</summary>
/// <param name="Event">The event name as received.</param>
/// <param name="Action">The event action as received.</param>
/// <param name="Target">The target repository as received.</param>
/// <param name="Issue">The issue number.</param>
/// <param name="Sender">The sender login as received.</param>
/// <param name="Delivery">The delivery id as received.</param>
/// <param name="Label">The label that was added.</param>
public sealed record IntakeDispatch(
    string Event,
    string Action,
    string Target,
    long Issue,
    string Sender,
    string Delivery,
    string Label);
