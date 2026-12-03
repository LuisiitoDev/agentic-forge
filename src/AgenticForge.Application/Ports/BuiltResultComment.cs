using System.Collections.Generic;

namespace AgenticForge.Application.Ports;

/// <summary>
/// The engine's canonical comment for an agent result, or the reasons it was refused (ADR-0047, invariant 6). Application-owned;
/// the adapter maps the Infrastructure type to it.
/// </summary>
public sealed record BuiltResultComment
{
    private BuiltResultComment(string? comment, IReadOnlyList<string> reasons)
    {
        Comment = comment;
        Reasons = reasons;
    }

    /// <summary>True when a comment was built.</summary>
    public bool IsAccepted => Comment is not null;

    /// <summary>The comment to post: heading, YAML fence, JSON fence, neutralized body. Null when refused.</summary>
    public string? Comment { get; }

    /// <summary>Why the result is refused, in the order reported. Empty when accepted.</summary>
    public IReadOnlyList<string> Reasons { get; }

    /// <summary>An accepted result with its <paramref name="comment"/>.</summary>
    public static BuiltResultComment Accepted(string comment) => new(comment, []);

    /// <summary>A refused result. <paramref name="reasons"/> must not be empty.</summary>
    public static BuiltResultComment Refused(IReadOnlyList<string> reasons) => new(null, reasons);
}
