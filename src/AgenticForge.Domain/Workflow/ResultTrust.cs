using System;
using System.Collections.Generic;
using System.Linq;

namespace AgenticForge.Domain.Workflow;

/// <summary>A result comment as the Application read it from GitHub. <paramref name="Status"/> is the YAML `status` text.</summary>
public sealed record ResultComment(string? Author, string CreatedAt, string Body, string Status);

/// <summary>A result that passed the trust rule. The status is already parsed.</summary>
public sealed record TrustedResult(Stage Stage, string CreatedAt, AgentStatus Status);

public static class ResultTrust
{
    private static readonly (string Heading, Stage Stage)[] Headings =
    [
        ("## BA result:", Stage.Ba),
        ("## Planner result:", Stage.Planner),
        ("## Coder result:", Stage.Coder),
        ("## Reviewer result:", Stage.Reviewer),
    ];

    /// <summary>The stage whose heading starts the body, if any (orchestrate.py:323, 335).</summary>
    public static Stage? StageOf(string? body)
    {
        foreach (var (heading, stage) in Headings)
        {
            if (body is not null && body.StartsWith(heading, StringComparison.Ordinal))
            {
                return stage;
            }
        }

        return null;
    }

    /// <summary>
    /// Every trusted result, oldest first. Trusted means authored by the engine's bot (exact login, a null author is
    /// untrusted) and starting with a stage heading (orchestrate.py:327-339, B-ORCH-024). The sort is stable, as Python's.
    /// </summary>
    public static IReadOnlyList<TrustedResult> Trusted(IEnumerable<ResultComment> comments, string botLogin) =>
        comments
            .Where(c => c.Author is not null && string.Equals(c.Author, botLogin, StringComparison.Ordinal))
            .Select(c => (Comment: c, Stage: StageOf(c.Body)))
            .Where(t => t.Stage is not null)
            .Select(t => new TrustedResult(t.Stage!.Value, t.Comment.CreatedAt, AgentStatuses.Parse(t.Comment.Status)))
            .OrderBy(r => r.CreatedAt, StringComparer.Ordinal)
            .ToList();

    /// <summary>The newest trusted result, optionally of one stage (orchestrate.py:319-325, 604-608). Null when none.</summary>
    public static TrustedResult? Latest(IEnumerable<ResultComment> comments, string botLogin, Stage? stage = null)
    {
        var all = Trusted(comments, botLogin);
        var matching = stage is null ? all : all.Where(r => r.Stage == stage.Value).ToList();
        return matching.Count == 0 ? null : matching[^1];
    }
}
