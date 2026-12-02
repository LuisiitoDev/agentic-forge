using System;
using System.Text.RegularExpressions;
using AgenticForge.Domain.Changes;

namespace AgenticForge.Domain.Results;

/// <summary>
/// The engine's own <c>Plan commit:</c> line (ADR-0047 decision 7). An agent's text must not contain a line of that
/// form, so the check is deliberately wider than the line the engine writes (deliver.py <c>has_plan_commit_line</c>).
/// </summary>
public static class PlanCommitLine
{
    // Python's re.I treats U+0130 and U+0131 as the letter i, and its \s also covers U+001C..U+001F; .NET does neither.
    private static readonly Regex Line = new(
        @"^[\s\x1c-\x1f]*plan[\s\x1c-\x1f]+comm[iI\u0130\u0131]t[\s\x1c-\x1f]*:",
        RegexOptions.CultureInvariant | RegexOptions.IgnoreCase,
        TimeSpan.FromSeconds(1));

    /// <summary>True when any line of the text, split as Python's <c>splitlines()</c> does, starts like the engine's line.</summary>
    public static bool IsPresentIn(string text)
    {
        ArgumentNullException.ThrowIfNull(text);
        foreach (string line in PythonText.SplitLines(text))
        {
            if (Line.IsMatch(line))
            {
                return true;
            }
        }

        return false;
    }
}
