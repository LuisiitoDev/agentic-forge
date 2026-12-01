using System;
using System.IO;
using System.Text;

namespace AgenticForge.Domain.Contracts;

/// <summary>
/// The contracts of this version of the engine. The schemas are embedded resources under <c>Schemas/</c>; see
/// <c>specs/004-contracts-v1</c> for the documentation and the examples.
/// </summary>
public static class Contracts
{
    /// <summary>The only <c>contractVersion</c> this reader accepts. Other values are refused, never guessed at.</summary>
    public const string SupportedVersion = "1.0";

    /// <summary>The normalised result of one agent run (BA, Planner, Coder, Reviewer).</summary>
    public static Contract AgentResultV1 { get; } = Load("agent-result.v1.schema.json", "agentic-forge/agent-result/1");

    /// <summary>The changed paths and patch an agent left in its working copy.</summary>
    public static Contract ChangeSetV1 { get; } = Load("change-set.v1.schema.json", "agentic-forge/change-set/1");

    private static Contract Load(string resourceName, string schemaId)
    {
        using Stream stream = typeof(Contracts).Assembly.GetManifestResourceStream(resourceName)
            ?? throw new InvalidOperationException($"The embedded schema '{resourceName}' is missing.");
        using StreamReader reader = new(stream, Encoding.UTF8);
        return new Contract(schemaId, reader.ReadToEnd());
    }
}
