using System;
using System.Collections.Generic;
using System.Text.RegularExpressions;
using AgenticForge.Application.Ports;

namespace AgenticForge.UnitTest.Requests;

/// <summary>
/// In-memory <see cref="IAgentResultReader"/>: reads <c>## Role result: status</c> headings, refuses a body that has
/// <c>MALFORMED</c> in it, and records every body read so tests can show untrusted text is never given to the reader.
/// </summary>
internal sealed partial class FakeResultReader : IAgentResultReader
{
    public List<string> Reads { get; } = [];

    /// <summary>When set, the reading names this agent instead of the heading's, to test a disagreeing block.</summary>
    public string? AgentOverride { get; set; }

    public AgentResultReading Read(string? comment)
    {
        Reads.Add(comment ?? string.Empty);
        var match = comment is null ? Match.Empty : Heading().Match(comment);
        if (!match.Success || comment!.Contains("MALFORMED", StringComparison.Ordinal))
        {
            return AgentResultReading.Refused([new ResultRefusal("$", "malformed", "not a valid result")]);
        }

        return AgentResultReading.Accepted("{}", AgentOverride ?? match.Groups[1].Value.ToLowerInvariant(), match.Groups[2].Value);
    }

    [GeneratedRegex(@"^## (BA|Planner|Coder|Reviewer) result: ([a-z-]+)")]
    private static partial Regex Heading();
}
