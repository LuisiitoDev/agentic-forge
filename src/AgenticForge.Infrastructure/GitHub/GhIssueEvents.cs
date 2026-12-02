using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;

namespace AgenticForge.Infrastructure.GitHub;

/// <summary>
/// <see cref="IIssueEvents"/> over the <c>gh</c> CLI: the call <c>orchestrate.cs</c> makes for <c>label_event_confirmed</c>
/// (<c>issues/{n}/events --paginate</c>), reduced to the three fields the port carries. Everything read is untrusted data.
/// A call that fails or output that is not a stream of event objects gives null; an empty log gives an empty list. Nothing
/// throws for an unknown (except cancellation).
/// </summary>
public sealed class GhIssueEvents : IIssueEvents
{
    private const int MaxKind = 50;
    private const string Projection = ".[] | {event: .event, label: .label.name, actor: .actor.login}";
    private readonly IGhRunner runner;

    /// <summary>Creates a reader that runs <c>gh</c> through <paramref name="runner"/>.</summary>
    public GhIssueEvents(IGhRunner runner)
    {
        this.runner = runner ?? throw new ArgumentNullException(nameof(runner));
    }

    /// <inheritdoc />
    public async Task<IReadOnlyList<IssueEvent>?> GetEventsAsync(RequestRef request, CancellationToken cancellationToken)
    {
        if (request is null || request.Issue <= 0 || !GhInputs.IsRepository(request.Repository))
        {
            return null;
        }

        string? output;
        try
        {
            var result = await runner.RunAsync(
                ["api", $"repos/{request.Repository}/issues/{request.Issue}/events", "--paginate", "--jq", Projection],
                cancellationToken).ConfigureAwait(false);
            output = result.Succeeded ? result.StdOut : null;
        }
        catch (Exception ex) when (ex is InvalidOperationException or System.ComponentModel.Win32Exception)
        {
            return null;
        }

        var values = output is null ? null : GhJson.ParseValues(output);
        if (values is null)
        {
            return null;
        }

        // One object per event, in the order gh printed the pages: GitHub lists events oldest first, page after page.
        var events = new List<IssueEvent>(values.Count);
        foreach (var value in values)
        {
            if (value.ValueKind != JsonValueKind.Object)
            {
                return null;
            }

            var kind = GhJson.Text(value, "event");
            if (!IsKind(kind))
            {
                continue;
            }

            var label = GhJson.Text(value, "label");
            var actor = GhJson.Text(value, "actor");
            events.Add(new IssueEvent(kind!, GhInputs.IsLabel(label) ? label : null, GhInputs.IsLogin(actor) ? actor : null));
        }

        return events;
    }

    /// <summary>An event name as GitHub writes it (<c>labeled</c>, <c>head_ref_deleted</c>): short lower-case words.</summary>
    private static bool IsKind(string? value)
    {
        if (value is not { Length: > 0 and <= MaxKind })
        {
            return false;
        }

        foreach (var c in value)
        {
            if (c is not ((>= 'a' and <= 'z') or '_'))
            {
                return false;
            }
        }

        return true;
    }
}
