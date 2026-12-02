using System;
using System.Collections.Generic;
using System.Text.RegularExpressions;
using AgenticForge.Application.Ports;

namespace AgenticForge.UnitTest.Requests;

/// <summary>
/// In-memory <see cref="IResultCommentBuilder"/>: refuses a result that contains <c>REFUSE</c> with one reason, and otherwise
/// rebuilds it as heading, a yaml fence with the heading's status, and the text <c>CANONICAL</c>. Every result built is recorded.
/// </summary>
internal sealed partial class FakeCommentBuilderForDelivery : IResultCommentBuilder
{
    public List<(string Result, string Agent)> Builds { get; } = [];

    public BuiltResultComment Build(string result, string agent)
    {
        Builds.Add((result, agent));
        if (result.Contains("REFUSE", StringComparison.Ordinal))
        {
            return BuiltResultComment.Refused(["the json block is refused"]);
        }

        var heading = Heading().Match(result);
        return BuiltResultComment.Accepted(
            $"{heading.Value}\n\n```yaml\nstatus: {heading.Groups[1].Value}\n```\n\n```json\n{{}}\n```\n\nCANONICAL\n");
    }

    [GeneratedRegex(@"^## [A-Za-z]+ result: ([a-z-]+)")]
    private static partial Regex Heading();
}
