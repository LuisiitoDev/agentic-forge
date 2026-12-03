using System;
using System.Globalization;
using System.Linq;
using System.Numerics;
using System.Text.Json.Nodes;
using AgenticForge.Domain.Contracts;

namespace AgenticForge.Infrastructure.AgentResults;

public static class AgentResultAdapter
{
    public static AgentResultReading Read(string role, string? body)
    {
        string agent = role switch
        {
            "BA" => "ba",
            "Planner" => "planner",
            "Coder" => "coder",
            "Reviewer" => "reviewer",
            _ => string.Empty,
        };

        if (agent.Length == 0)
        {
            return AgentResultReading.Refused("unknown-role");
        }

        var lines = YamlBlock.Lines(body);
        JsonObject result = new()
        {
            ["schema"] = "agentic-forge/agent-result/1",
            ["contractVersion"] = "1.0",
            ["agent"] = agent,
            ["body"] = YamlBlock.After(body),
        };

        string status = YamlScalars.Field(lines, "status");
        if (status.Length > 0)
        {
            result["status"] = status;
        }

        AddScalar(result, lines, "type");

        if (agent == "planner")
        {
            AddScalar(result, lines, "plan_dir");

            string app = YamlScalars.Nested(lines, "tasks", "app");
            string infra = YamlScalars.Nested(lines, "tasks", "infra");
            JsonObject? tasks = null;
            if (app.Length > 0)
            {
                CountReading count = CountReader.Read(app);
                if (count.IsRefused)
                {
                    return AgentResultReading.Refused(count.RefusalCode!);
                }

                tasks = new JsonObject { ["app"] = ToJsonNumber(count.Digits!) };
            }

            if (infra.Length > 0)
            {
                CountReading count = CountReader.Read(infra);
                if (count.IsRefused)
                {
                    return AgentResultReading.Refused(count.RefusalCode!);
                }

                tasks ??= new JsonObject();
                tasks["infra"] = ToJsonNumber(count.Digits!);
            }

            if (tasks is not null)
            {
                result["tasks"] = tasks;
            }

            if (lines.Any(line => line.StartsWith("paths:", StringComparison.Ordinal)))
            {
                var paths = YamlLists.List(lines, "paths");
                if (paths is null)
                {
                    return AgentResultReading.Refused("paths-unreadable");
                }

                JsonArray pathArray = [];
                foreach (string path in paths)
                {
                    pathArray.Add(path);
                }

                result["paths"] = pathArray;
            }
        }
        else if (agent == "reviewer")
        {
            string? refusal = AddCount(result, lines, "blocking") ?? AddCount(result, lines, "advisory");
            if (refusal is not null)
            {
                return AgentResultReading.Refused(refusal);
            }
        }

        string json = result.ToJsonString();
        ContractValidation validation = Contracts.AgentResultV1.Validate(json);
        return validation.IsValid
            ? AgentResultReading.Accepted(json)
            : AgentResultReading.Refused(validation.Errors[0].Code);
    }

    private static void AddScalar(JsonObject result, System.Collections.Generic.IReadOnlyList<string> lines, string key)
    {
        string value = YamlScalars.Field(lines, key);
        if (value.Length > 0)
        {
            result[key] = value;
        }
    }

    private static string? AddCount(JsonObject result, System.Collections.Generic.IReadOnlyList<string> lines, string key)
    {
        string value = YamlScalars.Field(lines, key);
        if (value.Length == 0)
        {
            return null;
        }

        CountReading count = CountReader.Read(value);
        if (count.IsRefused)
        {
            return count.RefusalCode;
        }

        result[key] = ToJsonNumber(count.Digits!);
        return null;
    }

    // The digits are the reader's text. BigInteger keeps every digit, and the JSON number has no leading zeros.
    private static JsonNode ToJsonNumber(string digits) =>
        JsonNode.Parse(BigInteger.Parse(digits, CultureInfo.InvariantCulture).ToString(CultureInfo.InvariantCulture))!;
}
