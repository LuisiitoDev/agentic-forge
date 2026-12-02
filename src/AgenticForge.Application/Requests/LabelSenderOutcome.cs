namespace AgenticForge.Application.Requests;

/// <summary>What <see cref="ConfirmLabelSender"/> concluded. Nothing has been written when this is returned.</summary>
public sealed record LabelSenderOutcome
{
    private LabelSenderOutcome()
    {
    }

    /// <summary>True when the issue's own events show the claimed sender added the label last.</summary>
    public bool IsConfirmed => Refusal is null;

    /// <summary>Why the claim was not confirmed; null when it was.</summary>
    public LabelSenderRefusal? Refusal { get; init; }

    internal static LabelSenderOutcome Confirmed() => new();

    internal static LabelSenderOutcome Refused(LabelSenderRefusal refusal) => new() { Refusal = refusal };
}
