using System;
using System.Collections.Generic;
using System.Globalization;

namespace AgenticForge.Domain.Results;

/// <summary>
/// The YAML the legacy readers expect, generated from validated values in one fixed shape: plain scalars, integers and
/// block lists (result_block.py <c>_yaml</c>). <c>tasks_done</c> and <c>tasks_not_done</c> are not written (no reader reads
/// them), and neither is an empty <c>paths</c> list.
/// </summary>
public static class ResultYaml
{
    /// <summary>The lines of the YAML, joined with a line feed, without the fence.</summary>
    public static string Write(YamlFacts facts)
    {
        ArgumentNullException.ThrowIfNull(facts);
        List<string> lines = [$"status: {facts.Status}"];
        AddScalar(lines, "type", facts.Type);
        AddScalar(lines, "plan_dir", facts.PlanDir);
        if (facts.TasksApp is not null || facts.TasksInfra is not null)
        {
            lines.Add("tasks:");
            AddCount(lines, "  app", facts.TasksApp);
            AddCount(lines, "  infra", facts.TasksInfra);
        }

        if (facts.Paths.Count > 0)
        {
            lines.Add("paths:");
            foreach (string path in facts.Paths)
            {
                lines.Add($"  - {path}");
            }
        }

        AddScalar(lines, "build", facts.Build);
        AddScalar(lines, "tests", facts.Tests);
        AddScalar(lines, "verdict", facts.Verdict);
        AddCount(lines, "blocking", facts.Blocking);
        AddCount(lines, "advisory", facts.Advisory);
        return string.Join('\n', lines);
    }

    private static void AddScalar(List<string> lines, string key, string? value)
    {
        if (value is not null)
        {
            lines.Add($"{key}: {value}");
        }
    }

    private static void AddCount(List<string> lines, string key, long? value)
    {
        if (value is not null)
        {
            lines.Add(string.Create(CultureInfo.InvariantCulture, $"{key}: {value}"));
        }
    }
}
