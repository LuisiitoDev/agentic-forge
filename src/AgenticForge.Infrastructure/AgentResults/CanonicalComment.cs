using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using AgenticForge.Domain.Contracts;
using AgenticForge.Domain.Results;

namespace AgenticForge.Infrastructure.AgentResults;

/// <summary>
/// The write side of ADR-0047: validates an agent's raw result once and rebuilds it as the engine's own comment
/// (result_block.py <c>canonical_comment</c>). No I/O. The text rules (heading, fences, safe characters, YAML, layout) are
/// in <c>AgenticForge.Domain.Results</c>; only what needs a JSON parser is here, because AR-06 keeps System.Text.Json out
/// of the Domain rules.
/// </summary>
public static class CanonicalComment
{
    private const string PlanCommitReason = "the result contains a 'Plan commit:' line, which only the engine writes";

    private static readonly string[] EngineKeys = ["schema", "agent", "body"];

    // The known keys, in the order the canonical JSON writes them.
    private static readonly string[] Order =
    [
        "contractVersion", "status", "type", "plan_dir", "tasks", "paths", "tasks_done", "tasks_not_done",
        "build", "tests", "verdict", "blocking", "advisory",
    ];

    /// <summary>
    /// The comment to post for a result with a json fence, or the reasons it is refused. <paramref name="result"/> starts
    /// with the heading; <paramref name="agent"/> is the dispatched role in lower case; <paramref name="neutralize"/> is
    /// applied to the Markdown body only, never to the validated values.
    /// </summary>
    public static CanonicalCommentResult Build(string result, string agent, Func<string, string>? neutralize = null)
    {
        ArgumentNullException.ThrowIfNull(result);
        ArgumentNullException.ThrowIfNull(agent);

        if (PlanCommitLine.IsPresentIn(result))
        {
            return CanonicalCommentResult.Refused([PlanCommitReason]);
        }

        ResultLayout layout = ResultLayout.Split(result, agent);
        if (!layout.IsValid)
        {
            return CanonicalCommentResult.Refused(layout.Reasons);
        }

        JsonDocument? document = Parse(layout.JsonText);
        if (document is null)
        {
            return CanonicalCommentResult.Refused(["the json block is not valid JSON"]);
        }

        using (document)
        {
            JsonElement root = document.RootElement;
            if (root.ValueKind != JsonValueKind.Object)
            {
                return CanonicalCommentResult.Refused(["the json block is not a JSON object"]);
            }

            try
            {
                List<string> reasons = JsonDuplicates.Find(root).Select(path => $"the field '{path}' appears more than once").ToList();
                reasons.AddRange(EngineKeys.Where(name => root.TryGetProperty(name, out _)).Select(name => $"the field '{name}' is written by the engine, not the agent"));
                if (reasons.Count > 0)
                {
                    return CanonicalCommentResult.Refused(reasons);
                }

                return Rebuild(root, layout, agent, neutralize ?? (text => text));
            }
            catch (InvalidOperationException)
            {
                // A string with a lone surrogate escape (\ud800): the parser takes the text but cannot decode it.
                // Python's json keeps it and the safe-character rule refuses it later; here it is refused as not JSON.
                return CanonicalCommentResult.Refused(["the json block is not valid JSON"]);
            }
        }
    }

    private static CanonicalCommentResult Rebuild(JsonElement root, ResultLayout layout, string agent, Func<string, string> neutralize)
    {
        JsonObject payload = new();
        foreach (JsonProperty property in root.EnumerateObject())
        {
            payload[property.Name] = JsonNode.Parse(property.Value.GetRawText());
        }

        payload["schema"] = "agentic-forge/agent-result/1";
        payload["agent"] = agent;
        payload["body"] = layout.Body;

        ContractValidation validation = Contracts.AgentResultV1.Validate(payload.ToJsonString());
        if (!validation.IsValid)
        {
            return CanonicalCommentResult.Refused(
                validation.Errors.Select(e => $"{(e.Location.Length > 0 ? e.Location : "/")} [{e.Code}] {e.Message}").ToList());
        }

        string status = root.GetProperty("status").GetString()!;
        if (layout.HeadingStatus != status)
        {
            return CanonicalCommentResult.Refused([$"the heading status '{layout.HeadingStatus}' differs from the json status '{status}'"]);
        }

        List<string> unsafeValues = [];
        foreach (string key in new[] { "paths", "tasks_done", "tasks_not_done" })
        {
            unsafeValues.AddRange(SafeValue.Reasons(key, Strings(root, key)));
        }

        if (unsafeValues.Count > 0)
        {
            return CanonicalCommentResult.Refused(unsafeValues);
        }

        StringBuilder canonical = new("{");
        bool first = true;
        foreach (string key in Order.Where(k => root.TryGetProperty(k, out _)))
        {
            canonical.Append(first ? string.Empty : ",").Append('"').Append(key).Append("\":");
            first = false;
            CanonicalJson.Write(canonical, root.GetProperty(key));
        }

        canonical.Append('}');
        return CanonicalCommentResult.Accepted(CanonicalLayout.Assemble(layout.HeadingLine, ResultYaml.Write(Facts(root, status)), canonical.ToString(), neutralize(layout.Body)));
    }

    private static YamlFacts Facts(JsonElement root, string status)
    {
        JsonElement tasks = root.TryGetProperty("tasks", out JsonElement t) ? t : default;
        return new YamlFacts(
            status,
            Text(root, "type"),
            Text(root, "plan_dir"),
            tasks.ValueKind == JsonValueKind.Object ? Count(tasks, "app") : null,
            tasks.ValueKind == JsonValueKind.Object ? Count(tasks, "infra") : null,
            Strings(root, "paths").ToList(),
            Text(root, "build"),
            Text(root, "tests"),
            Text(root, "verdict"),
            Count(root, "blocking"),
            Count(root, "advisory"));
    }

    private static string? Text(JsonElement element, string name) =>
        element.TryGetProperty(name, out JsonElement value) ? value.GetString() : null;

    private static long? Count(JsonElement element, string name) =>
        element.TryGetProperty(name, out JsonElement value) ? value.GetInt64() : null;

    private static IEnumerable<string> Strings(JsonElement element, string name) =>
        element.TryGetProperty(name, out JsonElement value) ? value.EnumerateArray().Select(item => item.GetString()!) : [];

    private static JsonDocument? Parse(string text)
    {
        try
        {
            return JsonDocument.Parse(text);
        }
        catch (JsonException)
        {
            return null;
        }
    }
}
