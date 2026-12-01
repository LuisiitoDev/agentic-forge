namespace AgenticForge.Domain.Workflow;

public enum Outcome
{
    /// <summary>Nothing to do; the event is logged and ignored.</summary>
    Ignored,

    /// <summary>Dispatch an agent workflow (see <see cref="Transition.Dispatch"/> and <see cref="Transition.Thread"/>).</summary>
    Dispatch,

    /// <summary>Run the review gate (DR-025) before the Reviewer is dispatched.</summary>
    Review,

    /// <summary>Change labels and wait; nothing is dispatched.</summary>
    Hold,

    /// <summary>The stage is blocked: the state becomes `blocked` and the reason is posted (DR-012).</summary>
    Blocked,
}

