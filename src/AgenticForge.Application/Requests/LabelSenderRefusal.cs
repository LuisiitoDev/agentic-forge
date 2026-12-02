namespace AgenticForge.Application.Requests;

/// <summary>Why <see cref="ConfirmLabelSender"/> did not confirm a label event.</summary>
public enum LabelSenderRefusal
{
    /// <summary>The event names no label, or the label is not on the issue any more.</summary>
    LabelNotOnIssue,

    /// <summary>The issue's events could not be read (fail closed, invariant 6).</summary>
    EventsUnreadable,

    /// <summary>The issue's events hold no `labeled` event for the label.</summary>
    NoMatchingEvent,

    /// <summary>The latest `labeled` event for the label is by someone other than the claimed sender, or by nobody.</summary>
    ActorMismatch,
}
