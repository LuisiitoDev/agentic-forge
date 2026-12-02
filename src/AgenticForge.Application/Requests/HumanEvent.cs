namespace AgenticForge.Application.Requests;

/// <summary>
/// A human label event as the workflow received it. Every field is a claim of whoever sent the event (ADR-0031), so none
/// of it is trusted: the sender's rights are read from GitHub, never taken from here.
/// </summary>
/// <param name="EventAction">The event and its action, for example <c>issues/labeled</c>.</param>
/// <param name="Label">The label the event names.</param>
/// <param name="Sender">The login the event names as the sender.</param>
/// <param name="LabelConfirmed">
/// Whether the issue's own events show that this sender added this label (ADR-0031). It is computed by another use case,
/// not here; a caller that has not confirmed it passes false and the event is ignored (fail closed).
/// </param>
public sealed record HumanEvent(string EventAction, string Label, string Sender, bool LabelConfirmed);
