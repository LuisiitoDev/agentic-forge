using System;
using AgenticForge.Application.Ports;
using AgenticForge.Domain.Guard;

namespace AgenticForge.Infrastructure.AgentResults;

/// <summary>
/// <see cref="IResultCommentBuilder"/> over <see cref="CanonicalComment"/>: the Markdown body is neutralized
/// (<see cref="ResultNeutralizer"/>) as deliver.py does, and the Infrastructure result is mapped to the Application one.
/// </summary>
public sealed class CanonicalResultCommentBuilder : IResultCommentBuilder
{
    /// <inheritdoc />
    public BuiltResultComment Build(string result, string agent)
    {
        ArgumentNullException.ThrowIfNull(result);
        ArgumentNullException.ThrowIfNull(agent);

        CanonicalCommentResult built = CanonicalComment.Build(result, agent, ResultNeutralizer.Neutralize);
        return built.IsAccepted ? BuiltResultComment.Accepted(built.Comment!) : BuiltResultComment.Refused(built.Reasons);
    }
}
