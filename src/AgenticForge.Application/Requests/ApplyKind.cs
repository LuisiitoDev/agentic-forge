namespace AgenticForge.Application.Requests;

/// <summary>What <see cref="ApplyTransition"/> did with a transition.</summary>
public enum ApplyKind
{
    /// <summary>The transition ignored the event; only a consumed signal label may have been removed.</summary>
    Ignored,

    /// <summary>Labels changed (and a comment may be posted); nothing was dispatched.</summary>
    Held,

    /// <summary>The state was applied; the review gate must run next and its transition be applied.</summary>
    ReviewPending,

    /// <summary>The agent was dispatched and its run completed; <see cref="ApplyOutcome.Run"/> says how it concluded.</summary>
    Dispatched,

    /// <summary>The labels already showed the transition applied, so the agent was not dispatched again.</summary>
    AlreadyDispatched,

    /// <summary>The request is blocked: by the transition, or because the agent run did not start or did not complete. Never a success.</summary>
    Blocked,
}
