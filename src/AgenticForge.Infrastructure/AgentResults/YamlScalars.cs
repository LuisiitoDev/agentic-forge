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
        int parentIndent = 0;
        int? childIndent = null;
        foreach (string line in lines)
        {
            Match parentMatch = Regex.Match(
                line,
                @"^(?<indent> *)" + Regex.Escape(parent) + @":[ \t]*(?:#.*)?$",
                RegexOptions.None);
            if (parentMatch.Success)
            {
                inParent = true;
                parentIndent = parentMatch.Groups["indent"].Length;
                childIndent = null;
                continue;
            }

            if (!inParent || Regex.IsMatch(line, @"^\s*(?:#.*)?$", RegexOptions.None))
            {
                continue;
            }

            int indentation = line.Length - line.TrimStart(' ').Length;
            if (indentation <= parentIndent)
            {
                inParent = false;
                continue;
            }

            childIndent ??= indentation;
            if (indentation == childIndent
                && Regex.IsMatch(line, @"^ *" + Regex.Escape(key) + ":", RegexOptions.None))
            {
                string value = Regex.Replace(
                    line,
                    @"^ *" + Regex.Escape(key) + @":[ \t]*",
                    "",
                    RegexOptions.None);
                return Regex.Replace(value, @"\s+#.*$", "", RegexOptions.None);
            }
        }

        return "";
    }
}
