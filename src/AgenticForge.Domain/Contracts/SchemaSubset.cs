using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;

namespace AgenticForge.Domain.Contracts;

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

    /// <summary>One check per assertion keyword (Strategy). A keyword missing from this table is refused.</summary>
    private static readonly Dictionary<string, KeywordCheck> KeywordChecks = new(StringComparer.Ordinal)
    {
        ["type"] = CheckTypeName,
        ["const"] = CheckAnyValue,
        ["enum"] = CheckArray,
        ["pattern"] = CheckPattern,
        ["minLength"] = CheckNonNegativeInteger,
        ["minItems"] = CheckNonNegativeInteger,
        ["minimum"] = CheckNumber,
        ["required"] = CheckRequiredNames,
        ["properties"] = CheckProperties,
        ["additionalProperties"] = CheckBoolean,
        ["items"] = CheckSubschema,
        ["allOf"] = CheckAllOf,
        ["if"] = CheckSubschema,
        ["then"] = CheckSubschema,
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
    internal static void CheckSupported(JsonElement schema, string where)
    {
        if (schema.ValueKind != JsonValueKind.Object)
        {
            throw new InvalidOperationException($"{where}: a schema must be a JSON object.");
        }

        foreach (JsonProperty keyword in schema.EnumerateObject())
        {
            if (!AnnotationKeywords.Contains(keyword.Name))
            {
                CheckAssertion(where, keyword);
            }
        }
    }

    /// <summary>Evaluates the instance and appends one error per failed constraint. Errors use JSON Pointers into the instance.</summary>
    internal static void Evaluate(JsonElement schema, JsonElement instance, string pointer, List<ContractError> errors)
    {
        if (schema.TryGetProperty("type", out JsonElement typeKeyword) && !MatchesType(typeKeyword.GetString()!, instance))
        {
            errors.Add(new ContractError(pointer, "type", $"Expected a {typeKeyword.GetString()}."));
            return;
        }

        EvaluateConstAndEnum(schema, instance, pointer, errors);

        switch (instance.ValueKind)
        {
            case JsonValueKind.String:
                EvaluateString(schema, instance.GetString()!, pointer, errors);
                break;
            case JsonValueKind.Number:
                EvaluateNumber(schema, instance, pointer, errors);
                break;
            case JsonValueKind.Array:
                EvaluateArray(schema, instance, pointer, errors);
                break;
            case JsonValueKind.Object:
                EvaluateObject(schema, instance, pointer, errors);
                break;
        }

        EvaluateAllOf(schema, instance, pointer, errors);
        EvaluateIfThen(schema, instance, pointer, errors);
    }

    private static void CheckAssertion(string where, JsonProperty keyword)
    {
        if (!KeywordChecks.TryGetValue(keyword.Name, out KeywordCheck? check))
        {
            throw new InvalidOperationException($"{where}: keyword '{keyword.Name}' is not supported by the contract validator.");
        }

        check(where, keyword.Name, keyword.Value);
    }

    private static void CheckTypeName(string where, string keyword, JsonElement value)
    {
        if (value.ValueKind != JsonValueKind.String || !TypeNames.Contains(value.GetString()!))
        {
            throw Unsupported(where, keyword, "must be one JSON type name");
        }
    }

    private static void CheckAnyValue(string where, string keyword, JsonElement value)
    {
        // `const` takes any JSON value.
    }

    private static void CheckArray(string where, string keyword, JsonElement value)
    {
        if (value.ValueKind != JsonValueKind.Array)
        {
            throw Unsupported(where, keyword, "must be an array");
        }
    }

    private static void CheckAllOf(string where, string keyword, JsonElement value)
    {
        CheckArray(where, keyword, value);
        int index = 0;
        foreach (JsonElement subschema in value.EnumerateArray())
        {
            CheckSupported(subschema, $"{where}/allOf/{index++}");
        }
    }

    private static void CheckRequiredNames(string where, string keyword, JsonElement value)
    {
        CheckArray(where, keyword, value);
        if (value.EnumerateArray().Any(item => item.ValueKind != JsonValueKind.String))
        {
            throw Unsupported(where, keyword, "must list strings");
        }
    }

    private static void CheckPattern(string where, string keyword, JsonElement value)
    {
        if (value.ValueKind != JsonValueKind.String)
        {
            throw Unsupported(where, keyword, "must be a string");
        }

        try
        {
            _ = EcmaPattern.Compile(value.GetString()!);
        }
        catch (ArgumentException)
        {
            throw Unsupported(where, keyword, "is not a valid regular expression");
        }
    }

    private static void CheckNonNegativeInteger(string where, string keyword, JsonElement value)
    {
        if (!IsNonNegativeInteger(value))
        {
            throw Unsupported(where, keyword, "must be a non-negative integer");
        }
    }

    private static void CheckNumber(string where, string keyword, JsonElement value)
    {
        if (value.ValueKind != JsonValueKind.Number)
        {
            throw Unsupported(where, keyword, "must be a number");
        }
    }

    private static void CheckBoolean(string where, string keyword, JsonElement value)
    {
        if (value.ValueKind is not (JsonValueKind.True or JsonValueKind.False))
        {
            throw Unsupported(where, keyword, "must be true or false (subschemas are not supported)");
        }
    }

    private static void CheckProperties(string where, string keyword, JsonElement value)
    {
        if (value.ValueKind != JsonValueKind.Object)
        {
            throw Unsupported(where, keyword, "must be an object of subschemas");
        }

        foreach (JsonProperty property in value.EnumerateObject())
        {
            CheckSupported(property.Value, $"{where}/properties/{Escape(property.Name)}");
        }
    }

    private static void CheckSubschema(string where, string keyword, JsonElement value) =>
        CheckSupported(value, $"{where}/{keyword}");

    private static void EvaluateConstAndEnum(JsonElement schema, JsonElement instance, string pointer, List<ContractError> errors)
    {
        if (schema.TryGetProperty("const", out JsonElement constant) && !JsonEquals(constant, instance))
        {
            errors.Add(new ContractError(pointer, "const", $"Must be {constant.GetRawText()}."));
        }

        if (schema.TryGetProperty("enum", out JsonElement allowed) && !allowed.EnumerateArray().Any(option => JsonEquals(option, instance)))
        {
            errors.Add(new ContractError(pointer, "enum", $"Must be one of {string.Join(", ", allowed.EnumerateArray().Select(option => option.GetRawText()))}."));
        }
    }

    private static void EvaluateAllOf(JsonElement schema, JsonElement instance, string pointer, List<ContractError> errors)
    {
        if (!schema.TryGetProperty("allOf", out JsonElement everyOf))
        {
            return;
        }

        foreach (JsonElement subschema in everyOf.EnumerateArray())
        {
            Evaluate(subschema, instance, pointer, errors);
        }
    }

    private static void EvaluateIfThen(JsonElement schema, JsonElement instance, string pointer, List<ContractError> errors)
    {
        if (!schema.TryGetProperty("if", out JsonElement condition))
        {
            return;
        }

        List<ContractError> probe = [];
        Evaluate(condition, instance, pointer, probe);
        if (probe.Count == 0 && schema.TryGetProperty("then", out JsonElement consequence))
        {
            Evaluate(consequence, instance, pointer, errors);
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

    private static void EvaluateNumber(JsonElement schema, JsonElement instance, string pointer, List<ContractError> errors)
    {
        if (schema.TryGetProperty("minimum", out JsonElement minimum)
            && instance.TryGetDecimal(out decimal number)
            && number < minimum.GetDecimal())
        {
            errors.Add(new ContractError(pointer, "minimum", $"Must be at least {minimum.GetRawText()}."));
        }
    }

    private static void EvaluateArray(JsonElement schema, JsonElement instance, string pointer, List<ContractError> errors)
    {
        if (schema.TryGetProperty("minItems", out JsonElement minItems) && instance.GetArrayLength() < minItems.GetInt32())
        {
            errors.Add(new ContractError(pointer, "minItems", $"Must have at least {minItems.GetInt32()} item(s)."));
        }

        if (!schema.TryGetProperty("items", out JsonElement itemSchema))
        {
            return;
        }

        int index = 0;
        foreach (JsonElement item in instance.EnumerateArray())
        {
            Evaluate(itemSchema, item, $"{pointer}/{index++}", errors);
        }
    }

    private static void EvaluateObject(JsonElement schema, JsonElement instance, string pointer, List<ContractError> errors)
    {
        HashSet<string> present = CheckDuplicateNames(instance, pointer, errors);
        CheckRequiredFields(schema, present, pointer, errors);

        JsonElement? declared = schema.TryGetProperty("properties", out JsonElement properties) ? properties : null;
        if (declared is { } declaredProperties)
        {
            EvaluateDeclaredProperties(declaredProperties, instance, pointer, errors);
        }

        if (schema.TryGetProperty("additionalProperties", out JsonElement additional) && additional.ValueKind == JsonValueKind.False)
        {
            CheckAdditionalProperties(instance, declared, pointer, errors);
        }
    }

    /// <summary>Reports every name that appears more than once. Returns the names present, for the required check.</summary>
    private static HashSet<string> CheckDuplicateNames(JsonElement instance, string pointer, List<ContractError> errors)
    {
        HashSet<string> present = new(StringComparer.Ordinal);
        foreach (JsonProperty property in instance.EnumerateObject())
        {
            if (!present.Add(property.Name))
            {
                errors.Add(new ContractError(Child(pointer, property.Name), "duplicate", $"The field '{property.Name}' appears more than once."));
            }
        }

        return present;
    }

    private static void CheckRequiredFields(JsonElement schema, HashSet<string> present, string pointer, List<ContractError> errors)
    {
        if (!schema.TryGetProperty("required", out JsonElement required))
        {
            return;
        }

        foreach (JsonElement name in required.EnumerateArray())
        {
            if (!present.Contains(name.GetString()!))
            {
                errors.Add(new ContractError(pointer, "required", $"Missing the required field '{name.GetString()}'."));
            }
        }
    }

    private static void EvaluateDeclaredProperties(JsonElement declared, JsonElement instance, string pointer, List<ContractError> errors)
    {
        foreach (JsonProperty property in declared.EnumerateObject())
        {
            if (instance.TryGetProperty(property.Name, out JsonElement value))
            {
                Evaluate(property.Value, value, Child(pointer, property.Name), errors);
            }
        }
    }

    /// <summary>`additionalProperties: false`: a field is unexpected unless it is declared. With no `properties`, every field is.</summary>
    private static void CheckAdditionalProperties(JsonElement instance, JsonElement? declared, string pointer, List<ContractError> errors)
    {
        foreach (JsonProperty property in instance.EnumerateObject())
        {
            bool isDeclared = declared is { } declaredProperties && declaredProperties.TryGetProperty(property.Name, out _);
            if (!isDeclared)
            {
                errors.Add(new ContractError(Child(pointer, property.Name), "additionalProperties", $"Unexpected field '{property.Name}'."));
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

    private static int CodePoints(string text) => text.EnumerateRunes().Count();

    private static string Child(string pointer, string name) => $"{pointer}/{Escape(name)}";

    private static string Escape(string name) => name.Replace("~", "~0", StringComparison.Ordinal).Replace("/", "~1", StringComparison.Ordinal);

    private static InvalidOperationException Unsupported(string where, string keyword, string requirement) =>
        new($"{where}: keyword '{keyword}' {requirement}.");
}
