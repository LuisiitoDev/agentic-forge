namespace AgenticForge.Application.Requests;

/// <summary>What <see cref="DecideHumanEvent"/> concluded about a human label event.</summary>
public enum HumanEventVerdict
{
    /// <summary>Nothing happens: the event is not an accepted human event, or the request is not eligible. See the reason.</summary>
    Ignored,

    /// <summary>The event starts or resumes the request: <see cref="HumanEventOutcome.Next"/> is the dispatch to make.</summary>
    Decided,

    /// <summary>The event is an accepted human event of another route (approval or retry), decided by another use case.</summary>
    OtherRoute,
}
