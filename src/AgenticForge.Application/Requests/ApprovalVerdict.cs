namespace AgenticForge.Application.Requests;

/// <summary>What <see cref="DecideApproval"/> concluded about a `ready-for-dev` label.</summary>
public enum ApprovalVerdict
{
    /// <summary>The approval stands: the Coder may be dispatched (or the request blocked for having no application tasks).</summary>
    Honoured,

    /// <summary>The approval is refused: `ready-for-dev` would be removed and the reason posted.</summary>
    Refused,

    /// <summary>The event is not an approval by an authorised human (the sender is not a human writer), so nothing happens.</summary>
    Ignored,
}
