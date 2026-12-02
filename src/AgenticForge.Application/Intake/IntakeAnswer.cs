namespace AgenticForge.Application.Intake;

/// <summary>What <see cref="DecideIntake"/> answered: a dispatch, or the fixed text of the reason to ignore.</summary>
public sealed record IntakeAnswer
{
    private IntakeAnswer(IntakeDispatch? dispatch, string ignoreReason)
    {
        Dispatch = dispatch;
        IgnoreReason = ignoreReason;
    }

    /// <summary>The dispatch, or null when the event is ignored.</summary>
    public IntakeDispatch? Dispatch { get; }

    /// <summary>The reason text without the `ignore ` prefix; empty for a dispatch. Never built from an input.</summary>
    public string IgnoreReason { get; }

    /// <summary>True when the event is forwarded to the engine.</summary>
    public bool IsDispatch => Dispatch is not null;

    internal static IntakeAnswer ToDispatch(IntakeDispatch dispatch) => new(dispatch, string.Empty);

    internal static IntakeAnswer ToIgnore(string reason) => new(null, reason);
}
