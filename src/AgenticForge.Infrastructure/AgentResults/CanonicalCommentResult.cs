using System.Collections.Generic;

namespace AgenticForge.Infrastructure.AgentResults;

/// <summary>The engine's canonical comment for an agent result, or the reasons nothing can be published (invariant 6).</summary>
public sealed record CanonicalCommentResult
{
    private CanonicalCommentResult(string? comment, IReadOnlyList<string> reasons)
    {
        Comment = comment;
        Reasons = reasons;
    }

    /// <summary>True when a comment was built.</summary>
    public bool IsAccepted => Comment is not null;

    /// <summary>The comment to post: heading, YAML fence, JSON fence, body. Null when refused.</summary>
    public string? Comment { get; }

    /// <summary>The reasons the result is refused, in the order they are reported. Empty when accepted.</summary>
    public IReadOnlyList<string> Reasons { get; }

    internal static CanonicalCommentResult Accepted(string comment) => new(comment, []);

    internal static CanonicalCommentResult Refused(IReadOnlyList<string> reasons) => new(null, reasons);
}
