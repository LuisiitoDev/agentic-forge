using System.Collections.Generic;
using System.Text.Json;

namespace AgenticForge.Infrastructure.AgentResults;

/// <summary>
/// The names that appear more than once in a JSON object, at any depth (result_block.py <c>_duplicates</c>). Where the
/// parser keeps the last value, this keeps the last value too when it descends, as the Python reader does.
/// </summary>
internal static class JsonDuplicates
{
    /// <summary>The paths (<c>/tasks/app</c>, names not escaped) of every repeated name, in the order the Python gives them.</summary>
    internal static List<string> Find(JsonElement element, string where = "")
    {
        List<string> found = [];
        if (element.ValueKind == JsonValueKind.Object)
        {
            List<string> order = [];
            Dictionary<string, JsonElement> last = [];
            foreach (JsonProperty property in element.EnumerateObject())
            {
                string name = property.Name;
                if (last.ContainsKey(name))
                {
                    found.Add($"{where}/{name}");
                }
                else
                {
                    order.Add(name);
                }

                last[name] = property.Value;
            }

            foreach (string name in order)
            {
                found.AddRange(Find(last[name], $"{where}/{name}"));
            }
        }
        else if (element.ValueKind == JsonValueKind.Array)
        {
            int index = 0;
            foreach (JsonElement item in element.EnumerateArray())
            {
                found.AddRange(Find(item, $"{where}/{index}"));
                index++;
            }
        }

        return found;
    }
}
