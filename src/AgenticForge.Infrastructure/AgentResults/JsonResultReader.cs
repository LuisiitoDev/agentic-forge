using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;
using AgenticForge.Domain.Contracts;

namespace AgenticForge.Infrastructure.AgentResults;

/// <summary>
/// Reads the JSON fence of a result comment (ADR-0047 decisions 1, 2 and 5). The agent's block is completed with
/// <c>schema</c>, <c>agent</c> and <c>body</c>, which the engine owns, and validated with the Domain contract. The heading
/// gives the role and the status; the status must equal the block's.
/// </summary>
public static class JsonResultReader
{
    private static readonly Regex Heading = new(
        @"^## (?<title>BA|Planner|Coder|Reviewer) result: (?<status>[a-z-]+)$",
        RegexOptions.CultureInvariant,
        TimeSpan.FromSeconds(1));

    private static readonly string[] EngineKeys = ["schema", "agent", "body"];

    public static JsonResultReading Read(string? comment)
    {
        if (string.IsNullOrEmpty(comment))
        {
            return JsonResultReading.Refused(string.Empty, "empty-comment", "The comment is empty.");
        }

        string[] lines = comment.Split('\n').Select(line => line.TrimEnd('\r')).ToArray();

        Match heading = Heading.Match(lines[0]);
        if (!heading.Success)
        {
            return JsonResultReading.Refused(string.Empty, "no-heading", "The comment does not start with a result heading.");
        }

        JsonFenceExtraction fence = JsonFence.Extract(lines);
        if (!fence.IsFound)
        {
            return JsonResultReading.Refused(string.Empty, fence.Code!, fence.Message!);
        }

        JsonObject? block = ParseObject(fence.Text!, out string? parseError);
        if (block is null)
        {
            return JsonResultReading.Refused(string.Empty, "invalid-json", parseError!);
        }

        foreach (string key in EngineKeys)
        {
            if (block.ContainsKey(key))
            {
                return JsonResultReading.Refused("/" + key, "engine-field", $"The block must not set '{key}': the engine fills it in.");
            }
        }

        string agent = heading.Groups["title"].Value.ToLowerInvariant();
        string headingStatus = heading.Groups["status"].Value;
        string body = string.Join('\n', lines[(fence.ClosingLine + 1)..]).Trim();

        JsonObject payload = new()
        {
            ["schema"] = "agentic-forge/agent-result/1",
            ["agent"] = agent,
            ["body"] = body,
        };
        foreach (KeyValuePair<string, JsonNode?> property in block.ToList())
        {
            block.Remove(property.Key);
            payload[property.Key] = property.Value;
        }

        string json = payload.ToJsonString();
        ContractValidation validation = Contracts.AgentResultV1.Validate(json);
        if (!validation.IsValid)
        {
            return JsonResultReading.Refused(validation.Errors);
        }

        string? blockStatus = (string?)payload["status"];
        if (blockStatus != headingStatus)
        {
            return JsonResultReading.Refused("/status", "status-mismatch", $"The heading says '{headingStatus}' and the block says '{blockStatus}'.");
        }

        return JsonResultReading.Accepted(json, agent, headingStatus);
    }

    private static JsonObject? ParseObject(string text, out string? error)
    {
        try
        {
            // A duplicate key is refused here, so a last-wins ambiguity never reaches the contract.
            using JsonDocument document = JsonDocument.Parse(text, new JsonDocumentOptions { AllowDuplicateProperties = false });
            JsonNode? node = JsonNode.Parse(text);
            if (node is JsonObject obj)
            {
                error = null;
                return obj;
            }

            error = "The json fence is not a JSON object.";
        }
        catch (Exception e) when (e is JsonException or ArgumentException)
        {
            error = "The json fence is not valid JSON, or repeats a key.";
        }

        return null;
    }
}
