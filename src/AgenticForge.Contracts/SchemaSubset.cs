using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Text.Json;

namespace AgenticForge.Contracts;

/// <summary>
/// The JSON Schema subset the contracts use (draft 2020-12 semantics for these keywords). A keyword outside the subset
/// is refused when the schema is read: it is never ignored, because an ignored constraint is a silently accepted payload
/// (Principle X, fail closed). Annotations (<c>$schema</c>, <c>$id</c>, <c>title</c>, <c>description</c>, <c>$comment</c>)
/// are allowed and have no effect.
/// </summary>
public static class SchemaSubset
{
    private static readonly HashSet<string> AnnotationKeywords = new(StringComparer.Ordinal)
    {
        "$schema", "$id", "title", "description", "$comment",
    };

    private static readonly HashSet<string> AssertionKeywords = new(StringComparer.Ordinal)
    {
        "type", "const", "enum", "pattern", "minLength", "minItems", "minimum", "required", "properties",
        "additionalProperties", "items", "allOf", "if", "then",
    };

    private static readonly HashSet<string> TypeNames = new(StringComparer.Ordinal)
    {
        "object", "array", "string", "integer", "number", "boolean", "null",
    };

    /// <summary>Validates a JSON instance against a schema in the subset. Throws if the schema is outside the subset.</summary>
    public static ContractValidation Validate(string schemaJson, string instanceJson)
    {
        ArgumentNullException.ThrowIfNull(schemaJson);
        ArgumentNullException.ThrowIfNull(instanceJson);

        using JsonDocument schema = JsonDocument.Parse(schemaJson);
        CheckSupported(schema.RootElement, "#");
        using JsonDocument instance = JsonDocument.Parse(instanceJson);
        List<ContractError> errors = [];
        Evaluate(schema.RootElement, instance.RootElement, string.Empty, errors);
        return new ContractValidation(errors);
    }

    /// <summary>Throws <see cref="InvalidOperationException"/> when the schema uses a keyword or form outside the subset.</summary>
    public static void CheckSupported(JsonElement schema, string where)
    {
        if (schema.ValueKind != JsonValueKind.Object)
        {
            throw new InvalidOperationException($"{where}: a schema must be a JSON object.");
        }

        foreach (JsonProperty keyword in schema.EnumerateObject())
        {
            string name = keyword.Name;
            JsonElement value = keyword.Value;
            if (AnnotationKeywords.Contains(name))
            {
                continue;
            }

            if (!AssertionKeywords.Contains(name))
            {
                throw new InvalidOperationException($"{where}: keyword '{name}' is not supported by the contract validator.");
            }

            switch (name)
            {
                case "type":
                    if (value.ValueKind != JsonValueKind.String || !TypeNames.Contains(value.GetString()!))
                    {
                        throw Unsupported(where, name, "must be one JSON type name");
                    }

                    break;
                case "enum":
                case "allOf":
                case "required":
                    if (value.ValueKind != JsonValueKind.Array)
                    {
                        throw Unsupported(where, name, "must be an array");
                    }

                    if (name == "allOf")
                    {
                        int index = 0;
                        foreach (JsonElement subschema in value.EnumerateArray())
                        {
                            CheckSupported(subschema, $"{where}/allOf/{index++}");
                        }
                    }
                    else if (name == "required" && value.EnumerateArray().Any(item => item.ValueKind != JsonValueKind.String))
                    {
                        throw Unsupported(where, name, "must list strings");
                    }

                    break;
                case "pattern":
                    if (value.ValueKind != JsonValueKind.String)
                    {
                        throw Unsupported(where, name, "must be a string");
                    }

                    try
                    {
                        _ = EcmaPattern.Compile(value.GetString()!);
                    }
                    catch (ArgumentException)
                    {
                        throw Unsupported(where, name, "is not a valid regular expression");
                    }

                    break;
                case "minLength":
                case "minItems":
                    if (!IsNonNegativeInteger(value))
                    {
                        throw Unsupported(where, name, "must be a non-negative integer");
                    }

                    break;
                case "minimum":
                    if (value.ValueKind != JsonValueKind.Number)
                    {
                        throw Unsupported(where, name, "must be a number");
                    }

                    break;
                case "additionalProperties":
                    if (value.ValueKind is not (JsonValueKind.True or JsonValueKind.False))
                    {
                        throw Unsupported(where, name, "must be true or false (subschemas are not supported)");
                    }

                    break;
                case "properties":
                    if (value.ValueKind != JsonValueKind.Object)
                    {
                        throw Unsupported(where, name, "must be an object of subschemas");
                    }

                    foreach (JsonProperty property in value.EnumerateObject())
                    {
                        CheckSupported(property.Value, $"{where}/properties/{Escape(property.Name)}");
                    }

                    break;
                case "items":
                    CheckSupported(value, $"{where}/items");
                    break;
                case "if":
                case "then":
                    CheckSupported(value, $"{where}/{name}");
                    break;
                case "const":
                    break;
            }
        }
    }

    /// <summary>
    /// Evaluates the instance and appends one error per failed constraint. Errors use JSON Pointers into the instance.
    /// </summary>
    internal static void Evaluate(JsonElement schema, JsonElement instance, string pointer, List<ContractError> errors)
    {
        if (schema.TryGetProperty("type", out JsonElement typeKeyword) && !MatchesType(typeKeyword.GetString()!, instance))
        {
            errors.Add(new ContractError(pointer, "type", $"Expected a {typeKeyword.GetString()}."));
            return;
        }

        if (schema.TryGetProperty("const", out JsonElement constant) && !JsonEquals(constant, instance))
        {
            errors.Add(new ContractError(pointer, "const", $"Must be {constant.GetRawText()}."));
        }

        if (schema.TryGetProperty("enum", out JsonElement allowed) && !allowed.EnumerateArray().Any(option => JsonEquals(option, instance)))
        {
            errors.Add(new ContractError(pointer, "enum", $"Must be one of {string.Join(", ", allowed.EnumerateArray().Select(option => option.GetRawText()))}."));
        }

        if (instance.ValueKind == JsonValueKind.String)
        {
            EvaluateString(schema, instance.GetString()!, pointer, errors);
        }

        if (instance.ValueKind == JsonValueKind.Number
            && schema.TryGetProperty("minimum", out JsonElement minimum)
            && instance.TryGetDecimal(out decimal number)
            && number < minimum.GetDecimal())
        {
            errors.Add(new ContractError(pointer, "minimum", $"Must be at least {minimum.GetRawText()}."));
        }

        if (instance.ValueKind == JsonValueKind.Array)
        {
            EvaluateArray(schema, instance, pointer, errors);
        }

        if (instance.ValueKind == JsonValueKind.Object)
        {
            EvaluateObject(schema, instance, pointer, errors);
        }

        if (schema.TryGetProperty("allOf", out JsonElement everyOf))
        {
            foreach (JsonElement subschema in everyOf.EnumerateArray())
            {
                Evaluate(subschema, instance, pointer, errors);
            }
        }

        if (schema.TryGetProperty("if", out JsonElement condition))
        {
            List<ContractError> probe = [];
            Evaluate(condition, instance, pointer, probe);
            if (probe.Count == 0 && schema.TryGetProperty("then", out JsonElement consequence))
            {
                Evaluate(consequence, instance, pointer, errors);
            }
        }
    }

    private static void EvaluateString(JsonElement schema, string text, string pointer, List<ContractError> errors)
    {
        if (schema.TryGetProperty("pattern", out JsonElement pattern) && !EcmaPattern.IsMatch(pattern.GetString()!, text))
        {
            errors.Add(new ContractError(pointer, "pattern", $"Must match {pattern.GetString()}."));
        }

        if (schema.TryGetProperty("minLength", out JsonElement minLength) && CodePoints(text) < minLength.GetInt32())
        {
            errors.Add(new ContractError(pointer, "minLength", $"Must not be shorter than {minLength.GetInt32()} character(s)."));
        }
    }

    private static void EvaluateArray(JsonElement schema, JsonElement instance, string pointer, List<ContractError> errors)
    {
        if (schema.TryGetProperty("minItems", out JsonElement minItems) && instance.GetArrayLength() < minItems.GetInt32())
        {
            errors.Add(new ContractError(pointer, "minItems", $"Must have at least {minItems.GetInt32()} item(s)."));
        }

        if (schema.TryGetProperty("items", out JsonElement itemSchema))
        {
            int index = 0;
            foreach (JsonElement item in instance.EnumerateArray())
            {
                Evaluate(itemSchema, item, $"{pointer}/{index++}", errors);
            }
        }
    }

    private static void EvaluateObject(JsonElement schema, JsonElement instance, string pointer, List<ContractError> errors)
    {
        HashSet<string> seen = new(StringComparer.Ordinal);
        foreach (JsonProperty property in instance.EnumerateObject())
        {
            if (!seen.Add(property.Name))
            {
                errors.Add(new ContractError(Child(pointer, property.Name), "duplicate", $"The field '{property.Name}' appears more than once."));
            }
        }

        if (schema.TryGetProperty("required", out JsonElement required))
        {
            foreach (JsonElement name in required.EnumerateArray())
            {
                if (!seen.Contains(name.GetString()!))
                {
                    errors.Add(new ContractError(pointer, "required", $"Missing the required field '{name.GetString()}'."));
                }
            }
        }

        bool hasProperties = schema.TryGetProperty("properties", out JsonElement properties);
        if (hasProperties)
        {
            foreach (JsonProperty declared in properties.EnumerateObject())
            {
                if (instance.TryGetProperty(declared.Name, out JsonElement value))
                {
                    Evaluate(declared.Value, value, Child(pointer, declared.Name), errors);
                }
            }
        }

        if (schema.TryGetProperty("additionalProperties", out JsonElement additional) && additional.ValueKind == JsonValueKind.False)
        {
            foreach (JsonProperty property in instance.EnumerateObject())
            {
                if (!hasProperties || !properties.TryGetProperty(property.Name, out _))
                {
                    errors.Add(new ContractError(Child(pointer, property.Name), "additionalProperties", $"Unexpected field '{property.Name}'."));
                }
            }
        }
    }

    private static bool MatchesType(string type, JsonElement value) => type switch
    {
        "object" => value.ValueKind == JsonValueKind.Object,
        "array" => value.ValueKind == JsonValueKind.Array,
        "string" => value.ValueKind == JsonValueKind.String,
        "boolean" => value.ValueKind is JsonValueKind.True or JsonValueKind.False,
        "null" => value.ValueKind == JsonValueKind.Null,
        "number" => value.ValueKind == JsonValueKind.Number,
        "integer" => value.ValueKind == JsonValueKind.Number && value.TryGetInt64(out _),
        _ => false,
    };

    private static bool JsonEquals(JsonElement expected, JsonElement actual)
    {
        if (expected.ValueKind != actual.ValueKind)
        {
            return false;
        }

        return expected.ValueKind == JsonValueKind.String
            ? string.Equals(expected.GetString(), actual.GetString(), StringComparison.Ordinal)
            : expected.GetRawText() == actual.GetRawText();
    }

    private static bool IsNonNegativeInteger(JsonElement value) =>
        value.ValueKind == JsonValueKind.Number && value.TryGetInt32(out int number) && number >= 0;

    private static int CodePoints(string text)
    {
        int count = 0;
        foreach (Rune rune in text.EnumerateRunes())
        {
            _ = rune;
            count++;
        }

        return count;
    }

    private static string Child(string pointer, string name) => $"{pointer}/{Escape(name)}";

    private static string Escape(string name) => name.Replace("~", "~0", StringComparison.Ordinal).Replace("/", "~1", StringComparison.Ordinal);

    private static InvalidOperationException Unsupported(string where, string keyword, string requirement) =>
        new($"{where}: keyword '{keyword}' {requirement}.");
}
