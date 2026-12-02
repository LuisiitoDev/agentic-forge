using System;
using AgenticForge.Domain.Changes;

namespace AgenticForge.Domain.Results;

/// <summary>Which protocol an agent's raw result is written in (result_block.py <c>has_json_fence</c>, ADR-0047).</summary>
public static class ResultProtocol
{
    /// <summary>
    /// True when the result is in the JSON protocol: the first code fence after the heading is labelled <c>json</c>. A result
    /// whose first fence is anything else is legacy YAML, even if its body later shows a json example. An unclosed or
    /// malformed json block still counts as the protocol, so the engine refuses it instead of passing it through. Lines end
    /// at a line feed only, as every other reader sees them.
    /// </summary>
    public static bool UsesJsonBlock(string text)
    {
        ArgumentNullException.ThrowIfNull(text);
        string[] lines = text.Split('\n');
        for (int i = 1; i < lines.Length; i++)
        {
            string line = lines[i];
            int ticks = 0;
            while (ticks < line.Length && line[ticks] == '`')
            {
                ticks++;
            }

            if (ticks >= 3)
            {
                string info = PythonText.Strip(line[ticks..]).ToLowerInvariant();
                return string.Equals(info, "json", StringComparison.Ordinal);
            }
        }

        return false;
    }
}
