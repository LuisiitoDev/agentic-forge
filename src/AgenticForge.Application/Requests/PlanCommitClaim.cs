using System;
using System.Text.RegularExpressions;

namespace AgenticForge.Application.Requests;

/// <summary>
/// The `Plan commit: &lt;40 hex&gt;` line of a Planner result comment (ADR-0047 decision 7). Only the first non-blank
/// line after the heading is read: the engine writes it there, and the same text later in the body is the agent's own and
/// is never a claim. Read it only from a comment the caller already trusts by author.
/// </summary>
internal sealed partial class PlanCommitClaim
{
    private const string Prefix = "Plan commit:";

    private PlanCommitClaim(bool isPresent, string? sha)
    {
        IsPresent = isPresent;
        Sha = sha;
    }

    /// <summary>No line: a plan posted before the binding existed, read as before.</summary>
    public static PlanCommitClaim Absent { get; } = new(false, null);

    /// <summary>True when the line is there, well formed or not.</summary>
    public bool IsPresent { get; }

    /// <summary>The 40 hex commit. Null when the line is absent or malformed.</summary>
    public string? Sha { get; }

    /// <summary>True when the line is there but is not exactly `Plan commit: ` and 40 hex characters.</summary>
    public bool IsMalformed => IsPresent && Sha is null;

    /// <summary>Reads the claim of a comment body.</summary>
    public static PlanCommitClaim Read(string body)
    {
        var lines = body.Split('\n');
        for (var i = 1; i < lines.Length; i++)
        {
            var line = lines[i].TrimEnd('\r');
            if (line.Trim().Length == 0)
            {
                continue;
            }

            if (!line.StartsWith(Prefix, StringComparison.Ordinal))
            {
                return Absent;
            }

            var match = Line().Match(line);
            return new PlanCommitClaim(true, match.Success ? match.Groups[1].Value : null);
        }

        return Absent;
    }

    /// <summary>True when this claim names <paramref name="headSha"/> (hex compared without regard to case).</summary>
    public bool Matches(string headSha) => Sha is not null && string.Equals(Sha, headSha, StringComparison.OrdinalIgnoreCase);

    [GeneratedRegex(@"^Plan commit: ([0-9a-fA-F]{40})$", RegexOptions.CultureInvariant, matchTimeoutMilliseconds: 1000)]
    private static partial Regex Line();
}
