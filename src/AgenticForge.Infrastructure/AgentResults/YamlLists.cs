using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.RegularExpressions;

namespace AgenticForge.Infrastructure.AgentResults;

public static class YamlLists
{
    public static IReadOnlyList<string>? List(IReadOnlyList<string> lines, string key)
    {
        List<string> output = [];
        bool inside = false;

        foreach (string line in lines)
        {
            Match match = Regex.Match(line, "^" + Regex.Escape(key) + ":(.*)$", RegexOptions.None);
            if (match.Success && !inside)
            {
                string rest = Regex.Replace(match.Groups[1].Value, @"\s+#.*$", "", RegexOptions.None).Trim();
                if (rest.Length == 0)
                {
                    inside = true;
                    continue;
                }

                if (rest.StartsWith('[') && rest.EndsWith(']'))
                {
                    string body = rest[1..^1].Trim();
                    return body.Length == 0
                        ? Array.Empty<string>()
                        : body.Split(',').Select(Scalar).ToArray();
                }

                return null;
            }

            if (inside && Regex.IsMatch(line, @"^\s*-\s", RegexOptions.None))
            {
                output.Add(Scalar(Regex.Replace(line, @"^\s*-\s*", "", RegexOptions.None)));
                continue;
            }

            if (inside && Regex.IsMatch(line, @"^\s*$", RegexOptions.None))
            {
                continue;
            }

            if (inside && Regex.IsMatch(line, @"^[^\s]", RegexOptions.None))
            {
                break;
            }

            if (inside)
            {
                return null;
            }
        }

        return output;
    }

    private static string Scalar(string value)
    {
        value = Regex.Replace(value, @"\s+#.*$", "", RegexOptions.None).Trim();
        if (value.Length >= 2 && value[0] == value[^1] && value[0] is '"' or '\'')
        {
            value = value[1..^1];
        }

        return value;
    }
}
