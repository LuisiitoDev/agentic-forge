using System.Collections.Generic;

namespace AgenticForge.Application.Requests;

/// <summary>
/// What <see cref="PublishChanges"/> decided and did: the comment to post and whether anything was pushed. The use case
/// posts nothing itself; the caller posts <see cref="Comment"/> (deliver.py always does, except when the job fails).
/// </summary>
public sealed record PublishChangesOutcome
{
    private PublishChangesOutcome()
    {
    }

    /// <summary>Published, not published, or failed.</summary>
    public required PublishChangesVerdict Verdict { get; init; }

    /// <summary>The comment to post: the engine's canonical comment, the agent's neutralized legacy result, or the blocked result. Null when failed.</summary>
    public string? Comment { get; init; }

    /// <summary>
    /// Why the engine replaced the agent's result with a blocked one (a secret, a forged line, a refused block, a refused
    /// change). Empty when the agent's own result is posted, even if that result says <c>blocked</c>.
    /// </summary>
    public IReadOnlyList<string> Reasons { get; init; } = [];

    /// <summary>The head commit of the plan branch after the push. Null when nothing was pushed.</summary>
    public string? HeadSha { get; init; }

    /// <summary>The message the job fails with. Null unless <see cref="Verdict"/> is <see cref="PublishChangesVerdict.Failed"/>.</summary>
    public string? Failure { get; init; }

    /// <summary>True when the changes were pushed.</summary>
    public bool IsPublished => Verdict == PublishChangesVerdict.Published;

    /// <summary>True when the engine replaced the agent's result with a blocked one.</summary>
    public bool IsBlocked => Reasons.Count > 0;

    internal static PublishChangesOutcome Posted(string comment, IReadOnlyList<string> reasons) =>
        new() { Verdict = PublishChangesVerdict.NotPublished, Comment = comment, Reasons = reasons };

    internal static PublishChangesOutcome Pushed(string comment, string headSha) =>
        new() { Verdict = PublishChangesVerdict.Published, Comment = comment, HeadSha = headSha };

    internal static PublishChangesOutcome Fail(string message) =>
        new() { Verdict = PublishChangesVerdict.Failed, Failure = message };
}
