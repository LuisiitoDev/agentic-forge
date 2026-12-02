using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;

namespace AgenticForge.UnitTest.Requests;

/// <summary>
/// <see cref="IGitHubWriter"/> that records every call in order into a shared log and, when given a reader fake, keeps its
/// labels and comments in step like GitHub would. <see cref="FailOn"/> makes the calls that start with it throw.
/// </summary>
internal sealed class RecordingGitHubWriter(FakeGitHubReader reader, List<string> log) : IGitHubWriter
{
    /// <summary>Calls whose log entry starts with this text throw; null fails nothing.</summary>
    public string? FailOn { get; set; }

    public List<string> Bodies { get; } = [];

    public Task AddLabelAsync(RequestRef request, string label, CancellationToken cancellationToken)
    {
        Record($"add:{label}");
        reader.Labels.Add(label);
        return Task.CompletedTask;
    }

    public Task RemoveLabelAsync(RequestRef request, string label, CancellationToken cancellationToken)
    {
        Record($"remove:{label}");
        reader.Labels.Remove(label);
        return Task.CompletedTask;
    }

    public Task EnsureLabelAsync(string repository, string label, CancellationToken cancellationToken)
    {
        Record($"ensure:{label}");
        return Task.CompletedTask;
    }

    public Task CommentAsync(RequestRef request, string body, CancellationToken cancellationToken)
    {
        Record("comment");
        Bodies.Add(body);
        if (!reader.Comments.TryGetValue(request.Issue, out var list))
        {
            reader.Comments[request.Issue] = list = [];
        }

        list.Add(new IssueComment("forge[bot]", $"2026-12-01T10:{list.Count:00}:00Z", body));
        return Task.CompletedTask;
    }

    private void Record(string entry)
    {
        if (FailOn is not null && entry.StartsWith(FailOn, StringComparison.Ordinal))
        {
            // A failing call is logged as an attempt, not as an effect.
            log.Add($"failed:{entry}");
            throw new InvalidOperationException($"write failed: {entry}");
        }

        log.Add(entry);
    }
}
