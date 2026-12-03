using System;
using AgenticForge.Domain.Changes;

namespace AgenticForge.Domain.Results;

/// <summary>The status of a result comment as the delivery reads it (deliver.py <c>yaml_status</c>).</summary>
public static class ResultStatus
{
    private const string Key = "status:";

    /// <summary>
    /// The <c>status:</c> of the first <c>yaml</c> fence of the text, or empty when there is none. The text is untrusted:
    /// lines end at a line feed only, as agent_yaml.py and the orchestrator read them (ME-72), so no other separator can make
    /// this reader see another status. A trailing <c>#</c> comment and surrounding double quotes are removed.
    /// </summary>
    public static string OfYaml(string text)
    {
        ArgumentNullException.ThrowIfNull(text);
        bool inside = false;
        foreach (string line in text.Split('\n'))
        {
            if (!inside)
            {
                inside = line.StartsWith("```yaml", StringComparison.Ordinal);
                continue;
            }

            if (line.StartsWith("```", StringComparison.Ordinal))
            {
                return string.Empty;
            }

            if (line.StartsWith(Key, StringComparison.Ordinal))
            {
                return Clean(line[Key.Length..]);
            }
        }

        return string.Empty;
    }

    private static string Clean(string value)
    {
        int start = 0;
        while (start < value.Length && PythonText.IsSpace(value[start]))
        {
            start++;
        }

        string rest = value[start..];
        for (int i = 1; i < rest.Length; i++)
        {
            if (rest[i] == '#' && PythonText.IsSpace(rest[i - 1]))
            {
                int cut = i - 1;
                while (cut > 0 && PythonText.IsSpace(rest[cut - 1]))
                {
                    cut--;
                }

                rest = rest[..cut];
                break;
            }
        }

        return PythonText.Strip(rest).Trim('"');
    }
}
