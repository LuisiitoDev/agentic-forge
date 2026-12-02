namespace AgenticForge.Domain.Intake;

/// <summary>The fixed text of each ignore reason, as intake.cs prints it. Never built from an input.</summary>
public static class IntakeIgnoreReasons
{
    /// <summary>The reason text without the `ignore ` prefix; empty for <see cref="IntakeIgnoreReason.None"/>.</summary>
    public static string Text(IntakeIgnoreReason reason) => reason switch
    {
        IntakeIgnoreReason.EventNotHandled => "event not handled",
        IntakeIgnoreReason.SenderIsBot => "sender is a bot",
        IntakeIgnoreReason.MalformedTarget => "malformed target",
        IntakeIgnoreReason.MalformedSender => "malformed sender",
        IntakeIgnoreReason.MalformedIssueNumber => "malformed issue number",
        IntakeIgnoreReason.PullRequest => "pull request",
        IntakeIgnoreReason.LabelNotHandled => "label not handled",
        IntakeIgnoreReason.LabelNotOnARequest => "label is not on a request",
        _ => string.Empty,
    };
}
