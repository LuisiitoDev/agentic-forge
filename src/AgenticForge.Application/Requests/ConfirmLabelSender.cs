using System;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;

namespace AgenticForge.Application.Requests;

/// <summary>
/// Third use case, read-only: a label event claims that <c>sender</c> added <c>label</c> to an issue; confirm it against
/// the issue's own events (ADR-0031). It is <c>label_event_confirmed</c> of <c>orchestrate.py</c> (lines 556-567, and
/// <c>LabelEventConfirmed</c> of <c>orchestrate.cs</c>) without its process call: the events come through
/// <see cref="IIssueEvents"/>, and nothing is written.
/// </summary>
/// <remarks>
/// The payload's sender and label are claims of whoever holds a dispatch token, so they are untrusted. The claim stands
/// only when the label is still on the issue and the latest `labeled` event for exactly that label was caused by that
/// sender. Logins compare case-insensitively (invariant lower-casing, as the orchestrator does) after trimming the actor;
/// the label name compares exactly. An unreadable log, no matching event, or a latest event with no actor all refuse
/// (invariant 6, fail closed); an earlier event is never used when the latest has no actor. `unlabeled` events do not
/// count, so a label removed and added again is judged by its latest addition.
/// </remarks>
public sealed class ConfirmLabelSender
{
    private const string LabeledEvent = "labeled";

    private readonly IGitHubReader _github;
    private readonly IIssueEvents _events;

    /// <summary>Creates the use case over the two read-only ports it needs.</summary>
    public ConfirmLabelSender(IGitHubReader github, IIssueEvents events)
    {
        _github = github ?? throw new ArgumentNullException(nameof(github));
        _events = events ?? throw new ArgumentNullException(nameof(events));
    }

    /// <summary>Confirms that <paramref name="sender"/> added <paramref name="label"/> to the issue of <paramref name="request"/>.</summary>
    public async Task<LabelSenderOutcome> ExecuteAsync(RequestRef request, string label, string sender, CancellationToken cancellationToken)
    {
        ArgumentNullException.ThrowIfNull(request);
        ArgumentNullException.ThrowIfNull(label);
        ArgumentNullException.ThrowIfNull(sender);

        if (label.Length == 0)
        {
            return LabelSenderOutcome.Refused(LabelSenderRefusal.LabelNotOnIssue);
        }

        var labels = await _github.GetLabelsAsync(request, cancellationToken).ConfigureAwait(false);
        if (!labels.Contains(label))
        {
            return LabelSenderOutcome.Refused(LabelSenderRefusal.LabelNotOnIssue);
        }

        var events = await _events.GetEventsAsync(request, cancellationToken).ConfigureAwait(false);
        if (events is null)
        {
            return LabelSenderOutcome.Refused(LabelSenderRefusal.EventsUnreadable);
        }

        IssueEvent? latest = null;
        foreach (var candidate in events)
        {
            if (string.Equals(candidate.Kind, LabeledEvent, StringComparison.Ordinal)
                && string.Equals(candidate.Label, label, StringComparison.Ordinal))
            {
                latest = candidate;
            }
        }

        if (latest is null)
        {
            return LabelSenderOutcome.Refused(LabelSenderRefusal.NoMatchingEvent);
        }

        var actor = latest.Actor?.Trim() ?? string.Empty;
        return actor.Length > 0 && string.Equals(actor.ToLowerInvariant(), sender.ToLowerInvariant(), StringComparison.Ordinal)
            ? LabelSenderOutcome.Confirmed()
            : LabelSenderOutcome.Refused(LabelSenderRefusal.ActorMismatch);
    }
}
