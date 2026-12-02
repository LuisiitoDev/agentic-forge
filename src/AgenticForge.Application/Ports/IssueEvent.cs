namespace AgenticForge.Application.Ports;

/// <summary>
/// One entry of an issue's event log, as read from GitHub. <paramref name="Kind"/> is the event name (`labeled`,
/// `unlabeled`, ...); <paramref name="Label"/> is the label it names, or null for an event that names none;
/// <paramref name="Actor"/> is the login that caused it, or null when the account is gone. All three are untrusted data.
/// </summary>
public sealed record IssueEvent(string Kind, string? Label, string? Actor);
