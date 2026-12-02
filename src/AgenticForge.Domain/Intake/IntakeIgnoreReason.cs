namespace AgenticForge.Domain.Intake;

/// <summary>Why the intake ignored an event. Listed in the order the checks run.</summary>
public enum IntakeIgnoreReason
{
    /// <summary>Not an ignore.</summary>
    None,

    /// <summary>The event is not `issues/labeled`.</summary>
    EventNotHandled,

    /// <summary>The sender is a bot, or the engine's own bot.</summary>
    SenderIsBot,

    /// <summary>The repository is not `owner/name` of safe characters.</summary>
    MalformedTarget,

    /// <summary>The sender login has unsafe characters.</summary>
    MalformedSender,

    /// <summary>The issue number is not a positive integer that fits in 64 bits.</summary>
    MalformedIssueNumber,

    /// <summary>The issue is a pull request.</summary>
    PullRequest,

    /// <summary>The label is not one the engine acts on.</summary>
    LabelNotHandled,

    /// <summary>`clarified` or `retry` on an issue that does not carry `forge`.</summary>
    LabelNotOnARequest,
}
