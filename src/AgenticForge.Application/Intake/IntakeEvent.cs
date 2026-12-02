using System.Collections.Generic;

namespace AgenticForge.Application.Intake;

/// <summary>
/// The facts of one issue event, as the Cli reads them from its environment (docs/intake-spec.md). Application-owned, so
/// that the Cli does not use the Domain type. It has no field for an issue title, body or comment text.
/// </summary>
/// <param name="EventName">The webhook event name, for example `issues`.</param>
/// <param name="Action">The event action, for example `labeled`.</param>
/// <param name="Repo">The target repository as `owner/name`.</param>
/// <param name="Sender">The login of the sender.</param>
/// <param name="SenderType">The account type of the sender, `Bot` for an app.</param>
/// <param name="Issue">The issue number as text, so that a malformed value can be refused.</param>
/// <param name="IsPullRequest">True when the issue is a pull request.</param>
/// <param name="Label">The label that was added.</param>
/// <param name="IssueLabels">The names of all labels on the issue.</param>
/// <param name="BotLogin">The engine's own bot login, empty when unknown.</param>
/// <param name="Delivery">The delivery id that is passed through to the dispatch.</param>
public sealed record IntakeEvent(
    string EventName,
    string Action,
    string Repo,
    string Sender,
    string SenderType,
    string Issue,
    bool IsPullRequest,
    string Label,
    IReadOnlyList<string> IssueLabels,
    string BotLogin,
    string Delivery);
