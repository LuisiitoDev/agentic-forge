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

/// <summary>Where a dispatched agent posts its result: the request issue, or the plan pull request once it exists.</summary>
public enum ResultThread
{
    Issue,
    PlanPullRequest,
}

/// <summary>
/// One ordered decision. Application performs: remove `ready-for-dev` if <see cref="RemoveReadyForDev"/>, apply
/// <see cref="State"/>, ensure labels if <see cref="EnsureLabels"/>, post the questions if
/// <see cref="PostClarificationQuestions"/>, then dispatch, run the review gate, or stop.
/// </summary>
public sealed record Transition
{
    public required Outcome Outcome { get; init; }

    public Reason Reason { get; init; } = Reason.None;

    public Stage? Dispatch { get; init; }

    public ResultThread Thread { get; init; } = ResultThread.Issue;

    public StateEffect State { get; init; } = StateEffect.Keep;

    public bool RemoveReadyForDev { get; init; }

    public bool PostClarificationQuestions { get; init; }

    public bool EnsureLabels { get; init; }

    public static Transition Ignore(Reason reason) => new() { Outcome = Outcome.Ignored, Reason = reason };

    public static Transition Block(Reason reason) => new()
    {
        Outcome = Outcome.Blocked,
        Reason = reason,
        State = StateEffect.Set(StateLabel.Blocked),
    };

    public static Transition Hold(StateEffect state, bool removeReadyForDev = false) => new()
    {
        Outcome = Outcome.Hold,
        State = state,
        RemoveReadyForDev = removeReadyForDev,
    };

    public static Transition Send(Stage stage, ResultThread thread, StateEffect state, bool removeReadyForDev = false) => new()
    {
        Outcome = Outcome.Dispatch,
        Dispatch = stage,
        Thread = thread,
        State = state,
        RemoveReadyForDev = removeReadyForDev,
    };
}
