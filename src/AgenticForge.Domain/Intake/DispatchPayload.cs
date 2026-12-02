namespace AgenticForge.Domain.Intake;

/// <summary>
/// The contract of the dispatch to the engine (docs/intake-spec.md). Field order is the order intake.cs writes them.
/// The issue is a number, not text. Rendering it as JSON is not a Domain concern.
/// </summary>
/// <param name="Event">The event name as received.</param>
/// <param name="Action">The event action as received.</param>
/// <param name="Target">The target repository as received.</param>
/// <param name="Issue">The issue number.</param>
/// <param name="Sender">The sender login as received.</param>
/// <param name="Delivery">The delivery id as received.</param>
/// <param name="Label">The label that was added.</param>
public sealed record DispatchPayload(
    string Event,
    string Action,
    string Target,
    long Issue,
    string Sender,
    string Delivery,
    string Label);
