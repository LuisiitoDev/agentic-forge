using System;
using System.Collections.Generic;

namespace AgenticForge.Infrastructure.AgentResults;

public static class YamlBlock
{
    public static IReadOnlyList<string> Lines(string? body)
    {
        if (body is null)
        {
            return Array.Empty<string>();
        }

        List<string> lines = [];
        bool inside = false;
        foreach (string line in body.Split('\n'))
        {
            string normalizedLine = line.TrimEnd('\r');
            if (normalizedLine.StartsWith("```yaml", StringComparison.Ordinal))
            {
                if (inside)
                {
                    continue;
                }

                inside = true;
                continue;
            }

            if (normalizedLine.StartsWith("```", StringComparison.Ordinal))
            {
                if (inside)
                {
                    break;
                }

                continue;
            }

            if (inside)
            {
                lines.Add(normalizedLine);
            }
        }

        return lines;
    }
}
