using System;
using System.Collections.Generic;

namespace AgenticForge.Infrastructure.AgentResults;

/// <summary>Finds the one fence labelled <c>json</c> in a result comment (ADR-0047 decision 1).</summary>
internal static class JsonFence
{
    internal static JsonFenceExtraction Extract(IReadOnlyList<string> lines)
    {
        int count = 0;
        List<string> content = [];
        int closingLine = -1;
        string? openLabel = null;
        bool openJson = false;
        for (int i = 1; i < lines.Count; i++)
        {
            string line = lines[i].TrimEnd();
            if (openLabel is null)
            {
                if (line.StartsWith("```", StringComparison.Ordinal))
                {
                    openLabel = line[3..].Trim();
                    openJson = openLabel == "json";
                    if (openJson)
                    {
                        count++;
                    }
                }
            }
            else if (line == "```")
            {
                if (openJson && count == 1)
                {
                    closingLine = i;
                }

                openLabel = null;
                openJson = false;
            }
            else if (openJson && count == 1)
            {
                content.Add(lines[i]);
            }
        }

        if (openLabel is not null)
        {
            return JsonFenceExtraction.Failed("unclosed-fence", "A code fence is never closed.");
        }

        return count switch
        {
            0 => JsonFenceExtraction.Failed("no-json-fence", "The comment has no json fence after the heading."),
            1 => JsonFenceExtraction.Found(string.Join('\n', content), closingLine),
            _ => JsonFenceExtraction.Failed("multiple-json-fences", "The comment has more than one json fence."),
        };
    }
}
