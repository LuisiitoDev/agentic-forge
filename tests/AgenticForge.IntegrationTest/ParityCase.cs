using System.Collections.Generic;

namespace AgenticForge.IntegrationTest;

/// <summary>
/// One input of result_block.py and what it gave: the canonical comment (also with a neutraliser applied to the body), or
/// the refusal reasons. Generated from the Python, never written by hand.
/// </summary>
/// <param name="Name">The case name.</param>
/// <param name="Agent">The dispatched agent.</param>
/// <param name="Input">The raw result text.</param>
/// <param name="Comment">The expected comment, or null when refused.</param>
/// <param name="Neutralized">The expected comment when the body goes through <c>@</c> to <c>@!</c> and upper case.</param>
/// <param name="Reasons">The expected refusal reasons, or null when accepted.</param>
public sealed record ParityCase(
    string Name,
    string Agent,
    string Input,
    string? Comment,
    string? Neutralized,
    IReadOnlyList<string>? Reasons)
{
    /// <summary>The test name in the runner.</summary>
    public override string ToString() => Name;
}
