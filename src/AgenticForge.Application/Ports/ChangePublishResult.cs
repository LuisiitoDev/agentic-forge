namespace AgenticForge.Application.Ports;

/// <summary>
/// The result of <see cref="IChangePublisher.PublishAsync"/>: the head commit the push left on the plan branch, or the
/// reason the publisher refused to push (the pull request is not open, comes from a fork, is not a forge pull request...).
/// A refusal means nothing was pushed.
/// </summary>
public sealed record ChangePublishResult
{
    private ChangePublishResult(string? headSha, string? refusal)
    {
        HeadSha = headSha;
        Refusal = refusal;
    }

    /// <summary>True when the changes were pushed.</summary>
    public bool IsPublished => HeadSha is not null;

    /// <summary>The 40 hex head commit of the plan branch after the push. Null when refused.</summary>
    public string? HeadSha { get; }

    /// <summary>Why nothing was pushed. Null when published.</summary>
    public string? Refusal { get; }

    /// <summary>The changes were pushed and <paramref name="headSha"/> is the new head of the plan branch.</summary>
    public static ChangePublishResult Published(string headSha) => new(headSha, null);

    /// <summary>Nothing was pushed, for <paramref name="reason"/>.</summary>
    public static ChangePublishResult Refused(string reason) => new(null, reason);
}
