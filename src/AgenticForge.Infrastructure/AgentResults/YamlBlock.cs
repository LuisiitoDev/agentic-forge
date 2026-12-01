using System;
using System.Collections.Generic;

namespace AgenticForge.Infrastructure.AgentResults;

public static class YamlBlock
{
    public static string After(string? body)
    {
        if (body is null)
        {
            return string.Empty;
        }

        bool inside = false;
        int lineStart = 0;
        while (lineStart <= body.Length)
        {
            int lineEnd = body.IndexOf('\n', lineStart);
            bool hasLineEnding = lineEnd >= 0;
            if (!hasLineEnding)
            {
                lineEnd = body.Length;
            }

            string line = body[lineStart..lineEnd];
            if (line.StartsWith("```yaml", StringComparison.Ordinal))
            {
                if (!inside)
                {
                    inside = true;
                }
            }
            else if (inside && line.StartsWith("```", StringComparison.Ordinal))
            {
                if (!hasLineEnding)
                {
                    return string.Empty;
                }

                int afterFence = lineEnd + 1;
                return body[afterFence..];
            }

            if (!hasLineEnding)
            {
                break;
            }

            lineStart = lineEnd + 1;
        }

        return string.Empty;
    }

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
