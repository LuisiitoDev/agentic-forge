using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;
using Xunit;

namespace AgenticForge.IntegrationTest;

/// <summary>
/// Reads the example result comments of ADR-0047 (heading, engine-written YAML fence, JSON fence, Markdown body) and
/// builds the AgentResult contract payload from one. Test-only: the production reader is a later step.
/// </summary>
internal static class ResultCommentFixtures
{
    private static readonly Regex Heading = new(@"^## (?<title>BA|Planner|Coder|Reviewer) result: (?<status>[a-z-]+)$", RegexOptions.CultureInvariant);

    internal static string Read(string set, string file) =>
        File.ReadAllText(Path.Combine(Root, set, file), Encoding.UTF8);

    internal static string[] FileNames(string set)
    {
        string folder = Path.Combine(Root, set);
        Assert.True(Directory.Exists(folder), $"The fixture folder {folder} is missing.");
        return Directory.GetFiles(folder, "*.md")
            .Select(Path.GetFileName)
            .Select(name => name!)
            .OrderBy(name => name, StringComparer.Ordinal)
            .ToArray();
    }

    /// <summary>The role of the heading, lower case, as the dispatch names it.</summary>
    internal static string Agent(string comment) => HeadingMatch(comment).Groups["title"].Value.ToLowerInvariant();

    internal static string HeadingStatus(string comment) => HeadingMatch(comment).Groups["status"].Value;

    /// <summary>The text of the one fence labelled <paramref name="label"/>. Fails the test if there is not exactly one.</summary>
    internal static string Fence(string comment, string label)
    {
        List<string> found = [];
        List<string>? current = null;
        foreach (string line in comment.Split('\n'))
        {
            if (current is null && line.StartsWith("```" + label, StringComparison.Ordinal))
            {
                current = [];
            }
            else if (current is not null && line.StartsWith("```", StringComparison.Ordinal))
            {
                found.Add(string.Join('\n', current));
                current = null;
            }
            else
            {
                current?.Add(line);
            }
        }

        Assert.Single(found);
        return found[0];
    }

    /// <summary>The Markdown after the last fence, which is the contract's <c>body</c>.</summary>
    internal static string Body(string comment)
    {
        int lastFence = comment.LastIndexOf("```", StringComparison.Ordinal);
        int afterFence = comment.IndexOf('\n', lastFence) + 1;
        return comment[afterFence..].Trim();
    }

    /// <summary>The contract payload: the agent's block plus the fields the engine fills in (schema, agent, body).</summary>
    internal static string Payload(string comment)
    {
        JsonObject block = JsonNode.Parse(Fence(comment, "json"))!.AsObject();
        JsonObject payload = new()
        {
            ["schema"] = "agentic-forge/agent-result/1",
            ["agent"] = Agent(comment),
            ["body"] = Body(comment),
        };
        foreach (KeyValuePair<string, JsonNode?> property in block.ToList())
        {
            block.Remove(property.Key);
            payload[property.Key] = property.Value;
        }

        return payload.ToJsonString();
    }

    private static Match HeadingMatch(string comment)
    {
        Match match = Heading.Match(comment.Split('\n')[0]);
        Assert.True(match.Success, "The comment does not start with a result heading.");
        return match;
    }

    private static string Root => Path.Combine(AppContext.BaseDirectory, "ResultComments");
}
