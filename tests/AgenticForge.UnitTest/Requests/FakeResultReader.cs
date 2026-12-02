using System;
using System.Collections.Generic;
using System.Text.RegularExpressions;
using AgenticForge.Application.Ports;

namespace AgenticForge.UnitTest.Requests;

/// <summary>
/// In-memory <see cref="IAgentResultReader"/>: reads <c>## Role result: status</c> headings, refuses a body that has
/// <c>MALFORMED</c> in it, and records every body read so tests can show untrusted text is never given to the reader.
/// A Planner reading carries <see cref="Plan"/> unless the body is a key of <see cref="PlansByBody"/>.
/// </summary>
internal sealed partial class FakeResultReader : IAgentResultReader
{
    public List<string> Reads { get; } = [];

    /// <summary>When set, the reading names this agent instead of the heading's, to test a disagreeing block.</summary>
    public string? AgentOverride { get; set; }

    /// <summary>The plan facts of a Planner reading: one path, one application task, no infrastructure task.</summary>
    public PlanSummary Plan { get; set; } = new(["src/app/"], "1", "0");

    /// <summary>Plan facts for one exact comment body, taking precedence over <see cref="Plan"/>.</summary>
    public Dictionary<string, PlanSummary> PlansByBody { get; } = [];

    public AgentResultReading Read(string? comment)
    {
        Reads.Add(comment ?? string.Empty);
        var match = comment is null ? Match.Empty : Heading().Match(comment);
        if (!match.Success || comment!.Contains("MALFORMED", StringComparison.Ordinal))
        {
            return AgentResultReading.Refused([new ResultRefusal("$", "malformed", "not a valid result")]);
        }

        var agent = match.Groups[1].Value.ToLowerInvariant();
        var plan = agent == "planner" ? PlansByBody.GetValueOrDefault(comment) ?? Plan : null;
        return AgentResultReading.Accepted("{}", AgentOverride ?? agent, match.Groups[2].Value, plan);
    }

    [GeneratedRegex(@"^## (BA|Planner|Coder|Reviewer) result: ([a-z-]+)")]
    private static partial Regex Heading();
}
