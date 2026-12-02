using System.Collections.Generic;
using System.Text;
using System.Text.Json;

namespace AgenticForge.Infrastructure.GitHub;

/// <summary>Reads the output of <c>gh api --paginate --jq</c>: one JSON value after another, as the orchestrator does.</summary>
internal static class GhJson
{
    /// <summary>Every top-level JSON value of <paramref name="output"/>, or null when any of it is not valid JSON.</summary>
    public static List<JsonElement>? ParseValues(string output)
    {
        var values = new List<JsonElement>();
        try
        {
            var reader = new Utf8JsonReader(Encoding.UTF8.GetBytes(output), new JsonReaderOptions { AllowMultipleValues = true });
            while (reader.Read())
            {
                using var document = JsonDocument.ParseValue(ref reader);
                values.Add(document.RootElement.Clone());
            }
        }
        catch (JsonException)
        {
            return null;
        }

        return values;
    }

    /// <summary>The strings of <paramref name="output"/>, or null when any value is not a string.</summary>
    public static List<string>? ParseStrings(string output)
    {
        var values = ParseValues(output);
        if (values is null)
        {
            return null;
        }

        var strings = new List<string>(values.Count);
        foreach (var value in values)
        {
            if (value.ValueKind != JsonValueKind.String)
            {
                return null;
            }

            strings.Add(value.GetString()!);
        }

        return strings;
    }

    /// <summary>A string property, or null when absent or not a string.</summary>
    public static string? Text(JsonElement element, string name) =>
        element.ValueKind == JsonValueKind.Object && element.TryGetProperty(name, out var value) && value.ValueKind == JsonValueKind.String
            ? value.GetString()
            : null;
}
