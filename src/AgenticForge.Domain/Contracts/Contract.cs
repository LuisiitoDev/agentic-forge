using System;
using System.Collections.Generic;
using System.Text.Json;

namespace AgenticForge.Domain.Contracts;

/// <summary>
/// One versioned payload contract: a schema id, its JSON Schema, and the supported <c>contractVersion</c>. Validation is
/// the same in both directions (reading a payload in, and checking one before it is written out).
/// </summary>
public sealed class Contract
{
    private readonly string _schemaJson;

    internal Contract(string schemaId, string schemaJson)
    {
        ArgumentException.ThrowIfNullOrEmpty(schemaId);
        ArgumentException.ThrowIfNullOrEmpty(schemaJson);

        using JsonDocument schema = JsonDocument.Parse(schemaJson);
        SchemaSubset.CheckSupported(schema.RootElement, "#");
        if (!schema.RootElement.TryGetProperty("$id", out JsonElement id) || id.GetString() != schemaId)
        {
            throw new InvalidOperationException($"The schema's $id must be '{schemaId}'.");
        }

        SchemaId = schemaId;
        _schemaJson = schemaJson;
    }

    /// <summary>The contract id, for example <c>agentic-forge/agent-result/1</c>. The last segment is the major version.</summary>
    public string SchemaId { get; }

    /// <summary>
    /// Validates a payload. An unsupported <c>contractVersion</c> is refused before the schema is consulted, and only
    /// that one reason is reported: the payload is never guessed at under another version's rules.
    /// </summary>
    public ContractValidation Validate(string json)
    {
        ArgumentNullException.ThrowIfNull(json);

        using JsonDocument? document = TryParse(json);
        if (document is null)
        {
            return new ContractValidation([new ContractError(string.Empty, "invalid-json", "The payload is not valid JSON.")]);
        }

        JsonElement root = document.RootElement;
        if (root.ValueKind == JsonValueKind.Object
            && root.TryGetProperty("contractVersion", out JsonElement version)
            && !(version.ValueKind == JsonValueKind.String && version.GetString() == Contracts.SupportedVersion))
        {
            return new ContractValidation([new ContractError(
                "/contractVersion",
                "unsupported-version",
                $"Contract version {version.GetRawText()} is not supported. This reader supports {Contracts.SupportedVersion}.")]);
        }

        using JsonDocument schema = JsonDocument.Parse(_schemaJson);
        List<ContractError> errors = [];
        SchemaSubset.Evaluate(schema.RootElement, root, string.Empty, errors);
        return new ContractValidation(errors);
    }

    private static JsonDocument? TryParse(string json)
    {
        try
        {
            return JsonDocument.Parse(json);
        }
        catch (JsonException)
        {
            return null;
        }
    }
}
