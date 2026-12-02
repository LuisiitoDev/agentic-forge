using System;

namespace AgenticForge.Domain.Results;

/// <summary>
/// The fixed shape of the engine's result comment (ADR-0047 decision 3): the heading, a generated YAML fence, the canonical
/// JSON fence, then the Markdown body. The optional <c>Plan commit:</c> line is not part of it: the delivery adds it.
/// </summary>
public static class CanonicalLayout
{
    /// <summary>Joins the parts. The body is written as given (neutralise it first) and omitted when empty.</summary>
    public static string Assemble(string headingLine, string yaml, string canonicalJson, string body)
    {
        ArgumentNullException.ThrowIfNull(headingLine);
        ArgumentNullException.ThrowIfNull(yaml);
        ArgumentNullException.ThrowIfNull(canonicalJson);
        ArgumentNullException.ThrowIfNull(body);

        string head = string.Join('\n', headingLine, string.Empty, "```yaml", yaml, "```", string.Empty, "```json", canonicalJson, "```");
        return head + (body.Length > 0 ? "\n\n" + body : string.Empty) + "\n";
    }
}
