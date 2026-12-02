using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Text.Json.Nodes;
using AgenticForge.Application.Ports;
using AgenticForge.Domain.Contracts;

namespace AgenticForge.Infrastructure.AgentResults;

/// <summary>
/// The Application's <see cref="IAgentResultReader"/> over <see cref="JsonResultReader"/> (ADR-0047). It maps the
/// reading to the Application types and builds the <see cref="PlanSummary"/> from the validated payload, never from the
/// comment. Fail closed: anything it cannot map is a refusal, and it never throws.
/// </summary>
public sealed class JsonAgentResultReader : IAgentResultReader
{
    public const string PlanUnreadable = "plan-unreadable";

    public AgentResultReading Read(string? comment)
    {
        try
        {
            JsonResultReading reading = JsonResultReader.Read(comment);
            if (!reading.IsValid)
            {
                return AgentResultReading.Refused(reading.Errors.Select(Map).ToList());
            }

            if (reading.Agent != "planner")
            {
                return AgentResultReading.Accepted(reading.Payload!, reading.Agent!, reading.Status!);
            }

            PlanSummary? plan = BuildPlan(reading.Payload!);
            return plan is null
                ? Refuse("/tasks", PlanUnreadable, "The plan's paths or task counts cannot be read.")
                : AgentResultReading.Accepted(reading.Payload!, reading.Agent, reading.Status!, plan);
        }
        catch (Exception e) when (e is JsonException or InvalidOperationException or FormatException or ArgumentException)
        {
            return Refuse(string.Empty, PlanUnreadable, "The result could not be read.");
        }
    }

    private static ResultRefusal Map(ContractError error) => new(error.Location, error.Code, error.Message);

    private static AgentResultReading Refuse(string location, string code, string message) =>
        AgentResultReading.Refused([new ResultRefusal(location, code, message)]);

    private static PlanSummary? BuildPlan(string payload)
    {
        JsonObject root = JsonNode.Parse(payload)!.AsObject();

        IReadOnlyList<string>? paths = null;
        if (root["paths"] is JsonArray array)
        {
            List<string> list = [];
            foreach (JsonNode? item in array)
            {
                if (item is not JsonValue value || !value.TryGetValue(out string? path))
                {
                    return null;
                }

                list.Add(path);
            }

            paths = list;
        }

        JsonObject? tasks = root["tasks"] as JsonObject;
        string? app = Count(tasks, "app");
        string? infra = Count(tasks, "infra");
        return app is null || infra is null ? null : new PlanSummary(paths, app, infra);
    }

    /// <summary>The decimal digits of a task count, empty when the key is absent, null when it is not a plain count.</summary>
    private static string? Count(JsonObject? tasks, string key)
    {
        if (tasks is null || !tasks.TryGetPropertyValue(key, out JsonNode? node))
        {
            return string.Empty;
        }

        if (node is not JsonValue)
        {
            return null;
        }

        CountReading reading = CountReader.Read(node.ToJsonString());
        return reading.IsRefused ? null : reading.Digits;
    }
}
