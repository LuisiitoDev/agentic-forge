using System;
using System.Collections.Generic;
using System.Text.RegularExpressions;

namespace AgenticForge.Infrastructure.AgentResults;

public static class YamlScalars
{
    public static string Field(IReadOnlyList<string> lines, string key)
    {
        foreach (string line in lines)
        {
            if (line.StartsWith(key + ":", StringComparison.Ordinal))
            {
                string value = Regex.Replace(line, "^" + Regex.Escape(key) + @":\s*", "", RegexOptions.None);
                value = Regex.Replace(value, @"\s+#.*$", "", RegexOptions.None);
                return Regex.Replace(value, "^\"|\"$", "", RegexOptions.None);
            }
        }

        return "";
    }

    public static string Nested(IReadOnlyList<string> lines, string parent, string key)
    {
        bool inParent = false;
        foreach (string line in lines)
        {
            if (Regex.IsMatch(line, "^" + Regex.Escape(parent) + @":\s*$", RegexOptions.None))
            {
                inParent = true;
                continue;
            }

            if (inParent && Regex.IsMatch(line, @"^[^\s]", RegexOptions.None))
            {
                inParent = false;
            }

            if (inParent && Regex.IsMatch(line, @"^\s+" + Regex.Escape(key) + ":", RegexOptions.None))
            {
                string value = Regex.Replace(line, @"^\s+" + Regex.Escape(key) + @":\s*", "", RegexOptions.None);
                return Regex.Replace(value, @"\s+#.*$", "", RegexOptions.None);
            }
        }

        return "";
    }
}
