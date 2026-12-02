using System.Collections.Generic;

namespace AgenticForge.Application.Requests;

/// <summary>
/// What <see cref="ApplyTransition"/> needs besides the transition: the signal label to consume and the facts the block
/// texts name. Every text fact is checked before it is posted; one that does not fit its shape reads as unknown or is left out.
/// </summary>
/// <param name="ConsumedLabel">The signal label (<c>clarified</c> or <c>retry</c>) removed first, even when the transition ignores the event.</param>
/// <param name="Agent">The bare agent name the block text names (<c>ba</c>, <c>planner</c>, ...).</param>
/// <param name="Conclusion">The conclusion of the run that ended, for the run-ended text.</param>
/// <param name="Status">The status of the result, for the unknown-status and no-stage text.</param>
/// <param name="Files">The files that caused a review block, listed in its text.</param>
/// <param name="RunUrl">The orchestrator run's URL, linked from a block text when it is an https URL.</param>
public sealed record ApplyContext(
    string? ConsumedLabel = null,
    string? Agent = null,
    string? Conclusion = null,
    string? Status = null,
    IReadOnlyList<string>? Files = null,
    string? RunUrl = null)
{
    /// <summary>No signal label and no facts.</summary>
    public static ApplyContext None { get; } = new();
}
