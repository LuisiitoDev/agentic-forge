namespace AgenticForge.Domain.Workflow;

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

