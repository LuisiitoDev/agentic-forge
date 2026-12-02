using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.RegularExpressions;
using AgenticForge.Domain.Changes;

namespace AgenticForge.Domain.Results;

/// <summary>
/// The text structure of an agent's result that has a json fence: the heading, the one json block, the Markdown after it
/// (result_block.py <c>canonical_comment</c>, before the JSON is parsed). Either the pieces, or the reasons it is refused.
/// </summary>
public sealed record ResultLayout
{
    private static readonly Regex Heading = new(
        @"^## (?<title>BA|Planner|Coder|Reviewer) result: (?<status>[a-z-]+)$",
        RegexOptions.CultureInvariant,
        TimeSpan.FromSeconds(1));

    private ResultLayout(IReadOnlyList<string> reasons, string headingLine, string headingStatus, string jsonText, string body)
    {
        Reasons = reasons;
        HeadingLine = headingLine;
        HeadingStatus = headingStatus;
        JsonText = jsonText;
        Body = body;
    }

    /// <summary>True when the heading and the one json fence were found.</summary>
    public bool IsValid => Reasons.Count == 0;

    /// <summary>Why the result is refused. Empty when valid.</summary>
    public IReadOnlyList<string> Reasons { get; }

    /// <summary>The first line of the result.</summary>
    public string HeadingLine { get; }

    /// <summary>The status named by the heading.</summary>
    public string HeadingStatus { get; }

    /// <summary>The lines of the json fence joined with a line feed.</summary>
    public string JsonText { get; }

    /// <summary>The text after the json fence, trimmed as Python's <c>strip()</c> does.</summary>
    public string Body { get; }

    /// <summary>
    /// Splits a result. <paramref name="agent"/> is the dispatched role in lower case; the heading must name it. The text is
    /// split on a line feed only, so a carriage return stays in its line.
    /// </summary>
    public static ResultLayout Split(string result, string agent)
    {
        ArgumentNullException.ThrowIfNull(result);
        ArgumentNullException.ThrowIfNull(agent);

        string[] lines = result.Split('\n');
        Match heading = Heading.Match(lines[0]);
        if (!heading.Success)
        {
            return Refused("the result does not start with a result heading");
        }

        string title = heading.Groups["title"].Value;
        string role = title switch { "BA" => "ba", "Planner" => "planner", "Coder" => "coder", _ => "reviewer" };
        if (role != agent)
        {
            return Refused($"the heading names the {title} role but the {agent} agent was dispatched");
        }

        IReadOnlyList<ResultFence>? scanned = ResultFences.Scan(lines);
        if (scanned is null)
        {
            return Refused("a code fence in the result is never closed");
        }

        ResultFence[] json = scanned.Where(fence => fence.Info == "json").ToArray();
        if (json.Length != 1)
        {
            return Refused($"expected exactly one json block, found {json.Length}");
        }

        string body = PythonText.Strip(string.Join('\n', lines[json[0].After..]));
        return new ResultLayout([], lines[0], heading.Groups["status"].Value, string.Join('\n', json[0].Content), body);
    }

    private static ResultLayout Refused(string reason) => new([reason], string.Empty, string.Empty, string.Empty, string.Empty);
}
