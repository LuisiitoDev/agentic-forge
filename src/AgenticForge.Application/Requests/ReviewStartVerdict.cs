namespace AgenticForge.Application.Requests;

/// <summary>What <see cref="DecideReviewStart"/> concluded about starting the Reviewer.</summary>
public enum ReviewStartVerdict
{
    /// <summary>The Reviewer may be dispatched to the plan pull request.</summary>
    Allowed,

    /// <summary>The Reviewer must not start: the request is blocked (by the review gate) or the plan binding failed.</summary>
    Blocked,
}
